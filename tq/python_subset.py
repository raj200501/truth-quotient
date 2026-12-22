"""Trusted, deliberately small Python-AST to Lean-list-IR translator.

Only isolated, pure positional function calls are modeled. Repository modules
are parsed, never imported. The CPython/compiler and this translator are trust
assumptions; Lean does not prove a general Python-language semantics theorem.

Strict mode (the default) refuses any module that runs code at import time.
Sliced mode (SourceView(..., sliced=True)) models only the function's
dependency slice: the modules it reads from must not rebind or patch the names
the slice uses (checked syntactically, in every scope), and every other
statement that runs at import time is returned as a located assumption instead
of a refusal. Sliced mode also lowers the loop and recursion idioms in
loop_idioms.py, each backed by a Lean lemma in lean/LoopIdioms.lean.
"""
from __future__ import annotations

import ast
import __future__
from collections import defaultdict
import copy
from dataclasses import asdict, dataclass, field
import hashlib
import importlib
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys

from . import loop_idioms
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
    def __init__(self, root: Path, snapshot: Snapshot, commit: str | None = None, sliced: bool = False):
        self.root, self.snapshot, self.commit = root.resolve(), snapshot, commit
        self.raw = {}
        self.modules = {}
        self.used = set()
        self.sliced = sliced
        self.facts = {}
        self._tops = None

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
            except RecursionError as exc:   # Python 3.11's parser gives up on deep nesting that 3.12 and later parse
                raise Unsupported(f"Cannot parse {name}: expressions nested too deeply for this Python's parser") from exc
        self.used.add(name)
        return self.modules[name]

    def bindings(self, name):
        """Reject module-level behavior that can rebind the modeled functions."""
        if getattr(self, "sliced", False):
            return self.module_facts(name).bindings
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
                if bindings and not getattr(self, "sliced", False):
                    raise Unsupported(f"Nonempty package initializer is outside import modeling: {initializer}")
        self.bindings(selected)
        return selected

    def local_top(self, top):
        """Whether an absolute import of `top` can resolve to a file of this repository."""
        if self._tops is None:
            self._tops = {name.split("/")[0].removesuffix(".py") for name in self.snapshot.files}
        return top in self._tops

    def module_facts(self, name):
        """Sliced mode: bindings, every binding site, writes, and import-time effects of one module."""
        if name in self.facts:
            self.used.add(name)
            return self.facts[name]
        tree = self.module(name)
        scan = _Scan()
        scan.visit(tree)
        bindings = {}
        for node in tree.body:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                bindings[node.name] = node
            elif isinstance(node,ast.ImportFrom) and node.module != "__future__":
                for alias in node.names:
                    if alias.name != "*":
                        bindings[alias.asname or alias.name] = (node,alias.name)
            elif isinstance(node,ast.Import):
                for alias in node.names:
                    bindings[alias.asname or alias.name.split(".")[0]] = ModuleImport(
                        alias.name if alias.asname else alias.name.split(".")[0])
        effects, trusted = [], []
        for node in tree.body:
            kind = self._effect(node,bindings,scan.sites)
            if kind == "stdlib-import":
                trusted += sorted(_import_tops(node))
            elif kind:
                effects.append((node.lineno,kind,ast.unparse(node).splitlines()[0][:100],node))
        facts = ModuleFacts(bindings,dict(scan.sites),scan.stores,scan.dynamic,effects,trusted)
        self.facts[name] = facts
        return facts

    def import_files(self, origin, node):
        """Repository files an import statement initializes, or None if one is not a repository file."""
        if isinstance(node,ast.ImportFrom):
            parts = []
            if node.level:
                parts = list(PurePosixPath(origin).parent.parts)
                if node.level - 1 > len(parts):
                    return None
                parts = parts[:len(parts)-(node.level-1)]
            parts += node.module.split(".") if node.module else []
            stems = ["/".join(parts)] if parts else []
            submodules = ["/".join([*parts,alias.name]) for alias in node.names if alias.name != "*"]
        else:
            stems, submodules = [alias.name.replace(".","/") for alias in node.names], []
        files = []
        for stem in stems:
            chain = stem.split("/")
            for i in range(1,len(chain)+1):
                prefix = "/".join(chain[:i])
                if prefix+"/__init__.py" in self.snapshot.files:
                    files.append(prefix+"/__init__.py")
                elif i == len(chain) and prefix+".py" in self.snapshot.files:
                    files.append(prefix+".py")
                elif i == len(chain):
                    return None
        for submodule in submodules:   # `from package import name` may import package/name
            files += [c for c in (submodule+".py",submodule+"/__init__.py") if c in self.snapshot.files]
        return files

    def _effect(self, node, bindings, sites):
        """None if a top-level statement cannot run code when the module is imported, else its kind."""
        if isinstance(node,ast.Pass) or (isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant)):
            return None
        if isinstance(node,(ast.Import,ast.ImportFrom)):
            if isinstance(node,ast.ImportFrom) and node.module == "__future__" and node.level == 0:
                return None
            tops = _import_tops(node)
            if (isinstance(node,ast.ImportFrom) and node.level) or any(self.local_top(t) for t in tops):
                return "local-import"
            return "stdlib-import" if tops <= STDLIB else "third-party-import"
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            if node.decorator_list:
                return "decorator"
            defaults = [*node.args.defaults,*[d for d in node.args.kw_defaults if d is not None]]
            return None if all(_literal(d) for d in defaults) else "default-argument"
        if isinstance(node,ast.ClassDef):
            if node.decorator_list or node.bases or node.keywords:
                return "class"
            inert = all(not isinstance(s,(ast.ClassDef,ast.Import,ast.ImportFrom,ast.If)) and
                        self._effect(s,bindings,sites) is None for s in node.body)
            return None if inert else "class"
        if isinstance(node,(ast.Assign,ast.AnnAssign)):
            return None if node.value is None or _literal(node.value) else "assignment"
        if isinstance(node,ast.If) and not node.orelse:
            if _is_main_guard(node.test):
                return None
            type_checking = bindings.get("TYPE_CHECKING")
            if (_is_type_checking(node.test) and isinstance(type_checking,tuple) and
                    type_checking[0].module == "typing" and len(sites.get("TYPE_CHECKING",[])) == 1):
                return None
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call):
            return "call"
        return type(node).__name__.lower()


STDLIB = frozenset(sys.stdlib_module_names)
# Reach: "own" can rebind only the module's own namespace; "any" can reach other modules too.
# Writing these through any object can change what a function computes.
FUNCTION_INTERNALS = frozenset({"__code__","__defaults__","__kwdefaults__"})
_DYNAMIC_CALLS = {"globals":("globals()","own"),"exec":("exec()","any"),"eval":("eval()","any"),
                  "__import__":("__import__()","any")}


@dataclass(frozen=True)
class ModuleImport:
    """`import name` binds a module object, never a modeled function."""
    name: str


@dataclass
class ModuleFacts:
    bindings: dict    # top-level def/import name -> node, (ImportFrom, name) or ModuleImport
    sites: dict       # module-global name -> line of every binding, in any scope
    stores: list      # (line, root name or None, attribute or None) for writes through attributes
    dynamic: list     # (line, description, reach) of namespace access that syntax cannot bound
    effects: list     # (line, kind, statement, node) run at import time and not modeled
    trusted: list     # standard-library modules imported at top level (trusted like CPython)


def _import_tops(node):
    if isinstance(node,ast.ImportFrom):
        return {node.module.split(".")[0]} if node.module and not node.level else set()
    return {alias.name.split(".")[0] for alias in node.names}


def _literal(node):
    if isinstance(node,ast.Constant):
        return True
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
        return isinstance(node.operand,ast.Constant) and type(node.operand.value) in (int,float,complex)
    if isinstance(node,(ast.Tuple,ast.List,ast.Set)):
        return all(_literal(e) for e in node.elts)
    if isinstance(node,ast.Dict):
        return all(k is not None and _literal(k) for k in node.keys) and all(_literal(v) for v in node.values)
    return False


def _is_main_guard(test):
    sides = {ast.dump(ast.Name("__name__",ast.Load())),ast.dump(ast.Constant("__main__"))}
    return (isinstance(test,ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0],ast.Eq)
            and {ast.dump(test.left),ast.dump(test.comparators[0])} == sides)


def _is_type_checking(test):
    return (isinstance(test,ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test,ast.Attribute) and test.attr == "TYPE_CHECKING" and isinstance(test.value,ast.Name)
        and test.value.id == "typing")


def _declared_globals(scope):
    """Names declared `global` directly in this function or class body."""
    names, stack = set(), list(ast.iter_child_nodes(scope))
    while stack:
        child = stack.pop()
        if isinstance(child,ast.Global):
            names.update(child.names)
        elif not isinstance(child,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.Lambda)):
            stack.extend(ast.iter_child_nodes(child))
    return names


def _root(node):
    while isinstance(node,ast.Attribute):
        node = node.value
    return node.id if isinstance(node,ast.Name) else None


class _Scan(ast.NodeVisitor):
    """Every binding of a module-global name in any scope, attribute writes, and dynamic access."""
    def __init__(self):
        self.sites, self.stores, self.dynamic = defaultdict(list), [], []
        self.scopes, self.hidden = [None], False

    def bind(self, name, node):
        scope = self.scopes[-1]
        if not self.hidden and (scope is None or name in scope):
            self.sites[name].append(node.lineno)

    def body(self, scope, statements):
        self.scopes.append(_declared_globals(scope))
        for statement in statements:
            self.visit(statement)
        self.scopes.pop()

    def visit_FunctionDef(self, node):
        for child in [*node.decorator_list,node.args,*([node.returns] if node.returns else [])]:
            self.visit(child)
        self.bind(node.name,node)
        self.body(node,node.body)
    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        for child in [*node.decorator_list,*node.bases,*node.keywords]:
            self.visit(child)
        self.bind(node.name,node)
        self.body(node,node.body)

    def visit_Lambda(self, node):
        self.visit(node.args)
        self.scopes.append(set())
        self.visit(node.body)
        self.scopes.pop()

    def visit_comprehension(self, node):
        hidden, self.hidden = self.hidden, True   # comprehension targets are local to it
        self.visit(node.target)
        self.hidden = hidden
        self.visit(node.iter)
        for condition in node.ifs:
            self.visit(condition)

    def visit_NamedExpr(self, node):
        hidden, self.hidden = self.hidden, False  # := binds in the enclosing non-comprehension scope
        self.bind(node.target.id,node)
        self.hidden = hidden
        self.visit(node.value)

    def visit_Name(self, node):
        if node.id == "__builtins__":
            self.dynamic.append((node.lineno,"__builtins__","any"))
        if isinstance(node.ctx,(ast.Store,ast.Del)):
            self.bind(node.id,node)

    def visit_Import(self, node):
        for alias in node.names:
            self.bind(alias.asname or alias.name.split(".")[0],node)

    def visit_ImportFrom(self, node):
        for alias in node.names:
            if alias.name == "*":
                self.dynamic.append((node.lineno,f"from {'.'*node.level}{node.module or ''} import *","own"))
            else:
                self.bind(alias.asname or alias.name,node)

    def visit_ExceptHandler(self, node):
        if node.name:
            self.bind(node.name,node)
        self.generic_visit(node)

    def visit_MatchAs(self, node):
        if node.name:
            self.bind(node.name,node)
        self.generic_visit(node)

    def visit_MatchStar(self, node):
        if node.name:
            self.bind(node.name,node)

    def visit_MatchMapping(self, node):
        if node.rest:
            self.bind(node.rest,node)
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if isinstance(node.ctx,(ast.Store,ast.Del)):
            self.stores.append((node.lineno,_root(node.value),node.attr))
        elif node.attr == "modules" and isinstance(node.value,ast.Name) and node.value.id == "sys":
            self.dynamic.append((node.lineno,"sys.modules","any"))
        elif node.attr == "__dict__":
            self.stores.append((node.lineno,_root(node.value),None))
        self.generic_visit(node)

    def visit_Call(self, node):
        func = node.func
        if isinstance(func,ast.Name) and func.id in _DYNAMIC_CALLS:
            self.dynamic.append((node.lineno,*_DYNAMIC_CALLS[func.id]))
        elif (isinstance(func,ast.Name) and func.id == "reload") or (
                isinstance(func,ast.Attribute) and func.attr == "reload" and _root(func.value) == "importlib"):
            self.dynamic.append((node.lineno,"reload()","any"))
        elif isinstance(func,ast.Name) and func.id == "vars":
            if not node.args:
                self.dynamic.append((node.lineno,"vars()","own"))
            else:
                self.stores.append((node.lineno,_root(node.args[0]),None))
        elif isinstance(func,ast.Name) and func.id in ("setattr","delattr") and node.args:
            named = len(node.args) > 1 and isinstance(node.args[1],ast.Constant) and isinstance(node.args[1].value,str)
            root = _root(node.args[0])
            if named:
                self.stores.append((node.lineno,root,node.args[1].value))
            elif root is None:
                self.dynamic.append((node.lineno,f"{func.id}() with a computed object and name","any"))
            else:
                self.stores.append((node.lineno,root,None))
        self.generic_visit(node)


def free_names(function):
    """Global names a function body reads when it runs (annotations excluded)."""
    hidden = set()
    for node in ast.walk(function.args):
        if isinstance(node,ast.arg) and node.annotation is not None:
            hidden.add(id(node.annotation))
    if function.returns is not None:
        hidden.add(id(function.returns))
    skip = set()
    for node in ast.walk(function):
        if id(node) in hidden:
            skip.update(id(n) for n in ast.walk(node))
    local = {n.arg for n in ast.walk(function) if isinstance(n,ast.arg)}
    local |= {n.id for n in ast.walk(function) if isinstance(n,ast.Name) and isinstance(n.ctx,(ast.Store,ast.Del))}
    return {n.id for n in ast.walk(function) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)
            and id(n) not in skip} - local


def check_slice(view, slice_names):
    """Sliced mode: refuse rebinding or patching of the slice; list everything else as assumptions."""
    every = set().union(*slice_names.values()) | {"sorted"}
    names_shown = sorted(every)
    assumptions, trusted = [], set()
    for module in sorted(view.used):
        facts = view.module_facts(module)
        for line,what,reach in facts.dynamic:
            # globals(), vars() and `import *` rebind only their own module, so they matter
            # only where the slice reads names; the rest can reach any module.
            if reach == "any" or module in slice_names:
                raise Unsupported(f"Dynamic namespace access ({what}) at {module}:{line} could rebind the modeled functions")
        for line,root,attribute in facts.stores:
            # A write to a slice object (rank_key.__code__), a write of a slice name through any
            # object (m.rank_key, even a local alias of a module), or a write of an unknown name
            # through a module-level or computed object could patch the slice.
            if (root in every or attribute in every or attribute in FUNCTION_INTERNALS
                    or (attribute is None and (root is None or root in facts.sites))):
                raise Unsupported(f"Attribute write at {module}:{line} could patch the modeled functions")
        for name in sorted(slice_names.get(module,())):
            sites = facts.sites.get(name,[])
            # Builtins the isolated copy uses must stay unbound in the module; every
            # other name must have exactly its one def/import binding.
            expected = 0 if name in loop_idioms.IDIOM_BUILTINS or name not in facts.bindings else 1
            if len(sites) != expected:
                raise Unsupported(f"{name} is bound at {module}:{','.join(map(str,sites))}; the slice depends on one binding")
        trusted.update(facts.trusted)
        for line,kind,text,node in facts.effects:
            if kind == "local-import":
                files = view.import_files(module,node)
                if files is not None and set(files) <= view.used:
                    continue   # it initializes only modules of the slice, whose code is checked and listed here
            assumptions.append({"kind":"unmodeled_import_time_code","path":module,"line":line,"effect":kind,
                                "statement":text,"names":names_shown,
                                "assumes":"Runs when the module is imported and is not modeled; assumed not to rebind or patch the names listed"})
    return assumptions,sorted(trusted)


def _heapq_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name == "heapq" and level == 0:
        return importlib.import_module("heapq")
    raise ImportError(f"Only the standard-library heapq module is importable here, not {name}")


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
    mode: str = "strict"
    assumptions: list = field(default_factory=list)
    idioms: list = field(default_factory=list)
    trusted_imports: list = field(default_factory=list)

    def manifest(self):
        # Strict-mode manifests keep their original keys.
        hidden = {"function"} | ({"mode","assumptions","idioms","trusted_imports"} if self.mode == "strict" else set())
        return {key:value for key,value in asdict(self).items() if key not in hidden}


def extract(view: SourceView, path: str, name: str) -> Extracted:
    view.used = set()
    sliced = getattr(view,"sliced",False)
    idioms, contracts, imports = [], [], []
    slice_names = defaultdict(set)   # module -> names whose single binding the slice relies on
    bindings = view.bindings(path)
    node = bindings.get(name)
    if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
        raise Unsupported(f"No matching top-level function: {path}:{name}")
    arguments = positional_args(node,2)
    if sliced:
        slice_names[path] |= {name} | free_names(node)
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
                if sliced:
                    slice_names[target_module].add(target_name)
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
                if sliced:
                    slice_names[target_module] |= free_names(target)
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
            if ((section.lower is None or (sliced and loop_idioms._const(section.lower,0))) and section.step is None
                    and isinstance(section.upper,ast.Name) and section.upper.id == arguments[1]):
                executed_operations += 1
                return Expr("take",lower(expression.value))
            raise Unsupported("Only [:k] with nonnegative k is modeled")
        if isinstance(expression,ast.Call) and isinstance(expression.func,ast.Name) and expression.func.id == "sorted":
            if "sorted" in environment or len(expression.args) != 1 or len(expression.keywords) != 1 or expression.keywords[0].arg != "key":
                raise Unsupported("Only the builtin sorted(values, key=rank_key) form is modeled")
            read_key(expression.keywords[0].value,path,environment)
            executed_operations += 1
            return Expr("sort",lower(expression.args[0]))
        if sliced and isinstance(expression,ast.Call):
            lowered = lower_call(expression)
            if lowered is not None:
                return lowered
        raise Unsupported(f"Unsupported expression: {type(expression).__name__}")

    def resolve_function(local):
        module, target_name, visited = path, local, set()
        while (module,target_name) not in visited:
            visited.add((module,target_name))
            slice_names[module].add(target_name)
            target = view.bindings(module).get(target_name)
            if isinstance(target,tuple):
                import_node,target_name = target
                module = view.imported_module(module,import_node)
                continue
            return (module,target) if isinstance(target,ast.FunctionDef) else None
        raise Unsupported("Cyclic helper import")

    def lower_call(call):
        """Sliced mode: heapq.nsmallest by its documented contract; recursive take helpers by their lemma."""
        func, library = call.func, None
        if isinstance(func,ast.Attribute) and func.attr == "nsmallest" and isinstance(func.value,ast.Name):
            if func.value.id not in environment and bindings.get(func.value.id) == ModuleImport("heapq"):
                library = ast.Import(names=[ast.alias("heapq",None if func.value.id == "heapq" else func.value.id)])
        elif isinstance(func,ast.Name) and func.id not in environment:
            bound = bindings.get(func.id)
            if (isinstance(bound,tuple) and bound[0].module == "heapq" and not bound[0].level
                    and bound[1] == "nsmallest"):
                library = ast.ImportFrom(module="heapq",level=0,
                                         names=[ast.alias("nsmallest",None if func.id == "nsmallest" else func.id)])
        if library is not None:
            if view.local_top("heapq"):
                raise Unsupported("A repository module shadows the standard-library heapq")
            if (len(call.args) != 2 or len(call.keywords) != 1 or call.keywords[0].arg != "key"
                    or not isinstance(call.args[0],ast.Name) or call.args[0].id != arguments[1]):
                raise Unsupported("Only heapq.nsmallest(k, values, key=rank_key) is modeled")
            read_key(call.keywords[0].value,path,environment)
            imports.append(library)
            contracts.append({"kind":"library_contract","call":ast.unparse(func),"path":path,"line":call.lineno,
                              "assumes":loop_idioms.NSMALLEST_CONTRACT})
            return Expr("take",Expr("sort",lower(call.args[1])))
        if isinstance(func,ast.Name) and func.id not in environment and func.id != name:
            resolved = resolve_function(func.id)
            if resolved and loop_idioms.is_recursive_take(resolved[1]):
                module_name,helper = resolved
                if helper.name != func.id:
                    raise Unsupported("A recursive helper must keep its own name, because it calls itself by name")
                if (len(call.args) != 2 or call.keywords or not isinstance(call.args[1],ast.Name)
                        or call.args[1].id != arguments[1]):
                    raise Unsupported("Only helper(values, k) calls to a recursive take helper are modeled")
                helpers[func.id] = copy.deepcopy(helper)
                slice_names[module_name] |= free_names(helper)
                idioms.append({**loop_idioms.record("recursive-take",helper.lineno,helper.end_lineno),
                               "path":module_name,"function":helper.name})
                contracts.append({"kind":"recursion_limit","path":module_name,"function":helper.name,
                                  "assumes":loop_idioms.RECURSION_LIMIT})
                return Expr("take",lower(call.args[0]))
        return None

    body = body_without_docstring(node)
    result = None
    if sliced and loop_idioms.is_recursive_take(node):
        result = Expr("take",INPUT)
        idioms.append({**loop_idioms.record("recursive-take",node.lineno,node.end_lineno),"path":path,"function":name})
        contracts.append({"kind":"recursion_limit","path":path,"function":name,"assumes":loop_idioms.RECURSION_LIMIT})
        body = []
    elif sliced:
        body = loop_idioms.normalize(body,arguments[1],idioms)
    for i,statement in enumerate(body):
        if isinstance(statement,ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0],ast.Name):
            target = statement.targets[0].id
            if (target in arguments or target == "sorted" or target in bindings
                    or (sliced and target in loop_idioms.IDIOM_BUILTINS)):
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
    if idioms or contracts:
        cost_faithful = False   # the cost model has no rule for loops, recursion, or heap selection
    # Compile only validated function bodies, with inert annotation strings.
    # No import, initializer, decorator, default, or other repository code runs.
    cloned = copy.deepcopy(node)
    if imports:
        # The standard-library import moves into the function body, so the
        # captured source stays runnable on its own (heapq only).
        start = 1 if len(cloned.body) > len(body_without_docstring(cloned)) else 0
        cloned.body[start:start] = list({ast.dump(i):i for i in imports}.values())
    module = ast.Module(body=[*helpers.values(),cloned],type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"__builtins__":{"sorted":sorted}}
    if sliced:
        namespace = {"__builtins__":{**loop_idioms.IDIOM_BUILTINS,"__import__":_heapq_import}}
    exec(compile(module,f"<tq-extracted:{path}:{name}>","exec",
                 flags=__future__.annotations.compiler_flag,dont_inherit=True),namespace)
    assumptions, trusted = [], []
    if sliced:
        if idioms or contracts:
            counterexample,checked = loop_idioms.falsify(namespace[name],result,representation)
            if counterexample is not None:
                raise Unsupported(f"Idiom lowering disagrees with the original function on {counterexample}")
            for item in idioms:
                item["small_inputs_agreeing"] = checked
        parts = PurePosixPath(path).parent.parts
        for i in range(1,len(parts)+1):
            initializer = "/".join(parts[:i])+"/__init__.py"
            if initializer in view.snapshot.files:
                view.module_facts(initializer)   # package initializers run before the module
        assumptions,trusted = check_slice(view,slice_names)
        assumptions = contracts + assumptions
    dependencies = sorted(view.used | {path})
    # A cached module may already have been read for a different entrypoint;
    # helper paths visited again are included by SourceView.module/bindings.
    return Extracted(path,name,arguments,result,representation,ast_digest(node),
                     hashlib.sha256(view.read(path)).hexdigest(),dependencies,
                     "from __future__ import annotations\n"+ast.unparse(module)+"\n",cost_faithful,namespace[name],
                     "sliced" if sliced else "strict",assumptions,idioms,trusted)
