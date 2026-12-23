"""Executable dependency slices of Python functions at one revision.

A slice is the smallest set of top-level statements, across the repository's own
modules, that a function needs in order to run: the statements that bind the
names it reads, transitively, plus statements that change those objects in
place.  Imports of the standard library are real.  Imports of packages the
checker does not have become stubs at run time (see stubs.py): an input whose
run touches one is left out instead of guessed.  Package initializers run only
for the names a slice takes from them.

Statements keep their original line numbers (the lines of statements outside the
slice are blanked), so coverage and tracebacks point at the real file.
"""
import ast
import os
import subprocess
import symtable
import sys

from . import astutil

STDLIB = set(sys.stdlib_module_names) | {"__future__"}
# Repository files never shadow these standard modules.
NEVER_SHADOWED = {"__future__", "typing", "os", "sys", "re", "json", "abc", "enum", "dataclasses",
                  "functools", "itertools", "collections", "math", "types", "copy", "string", "io"}
SKIP_DIRS = {".git", ".hg", ".tox", ".venv", "venv", "env", "node_modules", "__pycache__", "site-packages", "dist-packages", "build", "dist"}


class Tree:
    """Read-only view of a repository at one revision."""

    def files(self):
        raise NotImplementedError

    def read(self, path):
        raise NotImplementedError


class DictTree(Tree):
    def __init__(self, files):
        self._files = dict(files)

    def files(self):
        return set(self._files)

    def read(self, path):
        return self._files.get(path)


class OverlayTree(Tree):
    """Another tree with some files replaced (a working copy, or a planted change)."""

    def __init__(self, base, files):
        self.base = base
        self.overrides = dict(files)

    def files(self):
        return self.base.files() | set(self.overrides)

    def read(self, path):
        if path in self.overrides:
            return self.overrides[path]
        return self.base.read(path)


class DirTree(Tree):
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self._files = None

    def files(self):
        if self._files is None:
            out = set()
            for directory, dirs, names in os.walk(self.root):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
                for name in names:
                    if name.endswith(".py"):
                        out.add(os.path.relpath(os.path.join(directory, name), self.root).replace(os.sep, "/"))
            self._files = out
        return self._files

    def read(self, path):
        try:
            with open(os.path.join(self.root, path), encoding="utf-8", errors="replace") as handle:
                return handle.read()
        except OSError:
            return None


class GitTree(Tree):
    """A revision of a git repository; with a partial clone, blobs are fetched on first read."""

    def __init__(self, repo, revision):
        self.repo = repo
        self.revision = revision
        self._files = None
        self._cache = {}

    def _git(self, *args):
        return subprocess.run(["git", "-C", self.repo, *args], capture_output=True, timeout=120)

    def files(self):
        if self._files is None:
            result = self._git("ls-tree", "-r", "--name-only", self.revision)
            self._files = {line for line in result.stdout.decode("utf-8", "replace").splitlines() if line.endswith(".py")} if result.returncode == 0 else set()
        return self._files

    def read(self, path):
        if path not in self._cache:
            result = self._git("show", f"{self.revision}:{path}")
            self._cache[path] = result.stdout.decode("utf-8", "replace") if result.returncode == 0 else None
        return self._cache[path]


class Resolver:
    """Maps module names to repository files, the way running from the repository root would."""

    def __init__(self, tree, origin):
        self.tree = tree
        self.file_set = tree.files()
        self.dirs = set()
        for path in self.file_set:
            parts = path.split("/")[:-1]
            for i in range(1, len(parts) + 1):
                self.dirs.add("/".join(parts[:i]))
        root, name = self.place(origin)
        self.origin_root = root
        self.origin_name = name
        roots = [root, "", "src", "lib", "python"]
        self.roots = list(dict.fromkeys(r for r in roots if r == "" or r in self.dirs))

    def place(self, path):
        """(root, module name) for a file, following its chain of package initializers."""
        parts = path.split("/")
        directory, stem = parts[:-1], parts[-1][:-3]
        names = [] if stem == "__init__" else [stem]
        while directory and "/".join(directory + ["__init__.py"]) in self.file_set:
            names.insert(0, directory[-1])
            directory = directory[:-1]
        if directory and not ("/".join(parts[:-1] + ["__init__.py"]) in self.file_set):
            # No initializer next to the file: a namespace package or a script.  If
            # the file imports its own top directory by name, it runs from there.
            source = self.tree.read(path) or ""
            try:
                tree = ast.parse(source)
            except SyntaxError:
                tree = None
            tops = set()
            relative = False
            if tree is not None:
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        tops |= {a.name.split(".")[0] for a in node.names}
                    elif isinstance(node, ast.ImportFrom):
                        if node.level:
                            relative = True
                        elif node.module:
                            tops.add(node.module.split(".")[0])
            for i, part in enumerate(directory):
                if part in tops or (relative and i == 0):
                    return "/".join(directory[:i]), ".".join(directory[i:] + names)
        return "/".join(directory), ".".join(names) or stem

    def find(self, name):
        """(path, is_package) of a repository module, or None."""
        if not name:
            return None
        if name.split(".")[0] in NEVER_SHADOWED:
            return None
        relative = name.replace(".", "/")
        for root in self.roots:
            base = f"{root}/{relative}" if root else relative
            if base + ".py" in self.file_set:
                return base + ".py", False
            if base + "/__init__.py" in self.file_set:
                return base + "/__init__.py", True
            if base in self.dirs:
                return base, True
        return None

    def kind(self, name):
        if self.find(name) is not None:
            return "repo"
        if name.split(".")[0] in STDLIB:
            return "stdlib"
        return "external"


def dynamic_import(node):
    """The module named by importlib.import_module("name") or __import__("name"), else None."""
    if not isinstance(node, ast.Call) or not node.args:
        return None
    func = node.func
    name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else None
    if name not in ("import_module", "__import__"):
        return None
    first = node.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str) and first.value and not first.value.startswith("."):
        return first.value
    return None


def absolute_module(module_name, is_package, node):
    """Absolute name of the module an ImportFrom node imports from."""
    if not node.level:
        return node.module
    package = module_name if is_package else module_name.rpartition(".")[0]
    parts = package.split(".") if package else []
    if node.level - 1 > len(parts):
        return None
    base = parts[:len(parts) - (node.level - 1)]
    if node.module:
        base = base + node.module.split(".")
    return ".".join(base) if base else None


MUTATORS = {"append", "appendleft", "add", "update", "setdefault", "insert", "extend", "__setitem__", "register"}


def decorator_root(decorator):
    """The name a decorator expression starts from: register for @register("x"), app for @app.route("/")."""
    node = decorator.func if isinstance(decorator, ast.Call) else decorator
    while isinstance(node, (ast.Attribute, ast.Call, ast.Subscript)):
        node = node.func if isinstance(node, ast.Call) else node.value
    return node.id if isinstance(node, ast.Name) else None


def registering_functions(statements):
    """name -> names a top-level function's body (its nested functions included) changes in place:
    HANDLERS for `def register(name): def deco(fn): HANDLERS[name] = fn ...`."""
    out = {}
    for statement in statements:
        if not isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        roots = set()
        for node in ast.walk(statement):
            targets = []
            if isinstance(node, (ast.Assign, ast.Delete)):
                targets = node.targets
            elif isinstance(node, ast.AugAssign):
                targets = [node.target]
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in MUTATORS:
                targets = [node.func]
            for target in targets:
                if isinstance(target, (ast.Subscript, ast.Attribute)):
                    base = target.value
                    while isinstance(base, (ast.Subscript, ast.Attribute)):
                        base = base.value
                    if isinstance(base, ast.Name):
                        roots.add(base.id)
        if roots:
            out[statement.name] = roots
    return out


class Module:
    def __init__(self, name, path, is_package, source):
        self.name = name
        self.path = path
        self.is_package = is_package
        self.source = source or ""
        self.error = None
        try:
            self.tree = ast.parse(self.source)
            self.table = symtable.symtable(self.source, path, "exec")
        except (SyntaxError, ValueError) as error:
            self.tree = ast.Module(body=[], type_ignores=[])
            self.table = None
            self.error = f"{type(error).__name__}: {error}"
        self.statements = self.tree.body
        self.binds = [astutil.binds(s) for s in self.statements]
        self.mutates = [astutil.mutated_roots(s) for s in self.statements]
        self.settings = astutil.setting_statements(self.statements)
        self.registers = registering_functions(self.statements)
        # name -> top-level module it was imported from, for absolute imports at module level
        self.import_origin = {}
        for statement in self.statements:
            if isinstance(statement, ast.Import):
                for alias in statement.names:
                    self.import_origin[alias.asname or alias.name.split(".")[0]] = alias.name.split(".")[0]
            elif isinstance(statement, ast.ImportFrom) and not statement.level and statement.module:
                for alias in statement.names:
                    if alias.name != "*":
                        self.import_origin[alias.asname or alias.name] = statement.module.split(".")[0]
        self._tables = {}
        if self.table is not None:
            for child in self.table.get_children():
                self._tables.setdefault((child.get_name(), child.get_lineno()), child)

    @property
    def package(self):
        return self.name if self.is_package else self.name.rpartition(".")[0]

    def scope_table(self, node):
        return self._tables.get((node.name, node.lineno))


def table_globals(table):
    out = set()
    for symbol in table.get_symbols():
        if symbol.is_global() and (symbol.is_referenced() or symbol.is_assigned()):
            out.add(symbol.get_name())
    for child in table.get_children():
        out |= table_globals(child)
    return out


DYNAMIC_BINDERS = {"globals", "vars", "locals", "exec", "eval"}
# Attributes through which code can write into a module's namespace: sys.modules under any alias, frame and
# function globals, and the enum helpers that put an enumeration's members among the module's globals.
DYNAMIC_ATTRIBUTES = {"modules", "f_globals", "f_locals", "__globals__", "global_enum", "_convert_"}
# Names gettext.install can put among the builtins at run time: "_" always, the others through names=...
GETTEXT_BUILTINS = {"_", "gettext", "ngettext", "pgettext", "npgettext"}


def binds_dynamically(module):
    """Whether the module's own code can bind module-level names that its symbol table does not show: a star
    import; globals(), vars(), locals(), exec() or eval(), called or only named, also through builtins; an
    attribute named modules (sys.modules under any alias; not one called as a method), f_globals, f_locals or
    __globals__, also through getattr; enum.global_enum or Enum._convert_; import_module(__name__).  Attribute
    writes, through an import of the module itself or any other object, are attribute_stores'.  Matching too
    much only keeps stand-ins."""
    own = module.name
    builtins_names = {"__builtins__"} | {alias.asname or alias.name for node in ast.walk(module.tree)
                                         if isinstance(node, ast.Import) for alias in node.names if alias.name == "builtins"}
    called = {id(node.func) for node in ast.walk(module.tree) if isinstance(node, ast.Call)}   # sys.modules is never called
    for node in ast.walk(module.tree):
        if isinstance(node, ast.ImportFrom):
            names = {alias.name for alias in node.names}
            base = absolute_module(own, module.is_package, node)
            if ("*" in names or (base == "sys" and "modules" in names) or (base == "builtins" and names & DYNAMIC_BINDERS)
                    or (base == "enum" and "global_enum" in names)):
                return True
        elif isinstance(node, ast.Name) and node.id in DYNAMIC_BINDERS | {"global_enum"}:
            return True
        elif isinstance(node, ast.Attribute) and (
                (node.attr in DYNAMIC_ATTRIBUTES and not (isinstance(node.value, ast.Name) and node.value.id in ("self", "cls"))
                 and not (node.attr == "modules" and id(node) in called))
                or (node.attr in DYNAMIC_BINDERS and isinstance(node.value, ast.Name) and node.value.id in builtins_names)):
            return True
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) >= 2
              and isinstance(node.args[1], ast.Constant) and node.args[1].value in DYNAMIC_ATTRIBUTES | DYNAMIC_BINDERS):
            return True
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Name) and node.args[0].id == "__name__":
            func = node.func
            if (func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)) in ("import_module", "__import__"):
                return True
    return False


def top_bindings(module):
    """Names the module's own code visibly binds at module level, from the compiler's symbol table: assigned or
    imported at the top, or assigned or imported in a function or class that declares them global."""
    if module.table is None:
        return set()
    names = {s.get_name() for s in module.table.get_symbols() if s.is_assigned() or s.is_imported()}

    def declared_global(table):
        for child in table.get_children():
            names.update(s.get_name() for s in child.get_symbols() if s.is_declared_global() and (s.is_assigned() or s.is_imported()))
            declared_global(child)

    declared_global(module.table)
    return names


def defined_names(module):
    """Names the module's own code can bind at module level: top_bindings, every name the module's table lists
    as declared global (in any function, or the target of a walrus in a comprehension at the top), and in a
    package, the submodules its imports load (importing pkg.sub sets sub in pkg's namespace).  None when the
    module can also bind names the table does not show (binds_dynamically)."""
    if module.table is None or binds_dynamically(module):
        return None
    names = top_bindings(module) | {s.get_name() for s in module.table.get_symbols() if s.is_declared_global()}
    if module.is_package:
        for node in ast.walk(module.tree):
            loaded = []
            if isinstance(node, ast.ImportFrom):
                base = absolute_module(module.name, True, node) or ""
                loaded = [base] + [f"{base}.{alias.name}" for alias in node.names]
            elif isinstance(node, ast.Import):
                loaded = [alias.name for alias in node.names]
            for full in loaded:
                if full.startswith(module.name + "."):
                    names.add(full[len(module.name) + 1:].split(".")[0])
    return names


def attribute_stores(module):
    """Attribute names the module's code sets on an object other than self or cls (`core.DEBUG = False`,
    `_m.DEBUG = DEBUG`, `setattr(builtins, "N", f)`): code outside a module can bind the module's globals that
    way.  Matching too much only keeps stand-ins."""
    def root(node):
        while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
            node = node.func if isinstance(node, ast.Call) else node.value
        return node.id if isinstance(node, ast.Name) else None

    out = set()
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store) and root(node.value) not in ("self", "cls"):
            out.add(node.attr)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "setattr"
              and len(node.args) >= 2 and root(node.args[0]) not in ("self", "cls")
              and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str)):
            out.add(node.args[1].value)
    return out


def scope_names(table):
    """Per scope below the module (a tuple of the enclosing function and class names): the names the scope
    binds itself or takes from an enclosing function, and the names it reads from the module or the builtins.
    Scope () holds every name read at module level."""
    bound, read = {}, {(): {s.get_name() for s in table.get_symbols() if s.is_referenced()}}

    def walk(t, path):
        for child in t.get_children():
            here = path + (child.get_name(),)
            for s in child.get_symbols():
                if s.is_local() or s.is_free():
                    bound.setdefault(here, set()).add(s.get_name())
                elif s.is_global() and s.is_referenced():
                    read.setdefault(here, set()).add(s.get_name())
            walk(child, here)

    walk(table, ())
    return bound, read


def loads(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def definition_reads(module, node):
    """Globals a def or class needs: when the statement runs and whenever its code runs later."""
    out = set()
    for decorator in node.decorator_list:
        out |= loads(decorator)
    if isinstance(node, ast.ClassDef):
        for base in node.bases:
            out |= loads(base)
        for keyword in node.keywords:
            out |= loads(keyword.value)
    else:
        for default in node.args.defaults + [d for d in node.args.kw_defaults if d is not None]:
            out |= loads(default)
        for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs + [a for a in (node.args.vararg, node.args.kwarg) if a]:
            if arg.annotation is not None:
                out |= loads(arg.annotation)
        if node.returns is not None:
            out |= loads(node.returns)
    table = module.scope_table(node)
    if table is not None:
        out |= table_globals(table)
    else:
        out |= loads(node)
    if isinstance(node, ast.ClassDef):
        for statement in node.body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                out |= definition_reads(module, statement) if table is None else set()
                for decorator in statement.decorator_list:
                    out |= loads(decorator)
    return out


class Slicer:
    """Computes the slice of one or more top-level names of a module, across modules."""

    def __init__(self, tree, origin, whole=False):
        self.tree = tree
        self.resolver = Resolver(tree, origin)
        self.modules = {}
        self.selected = {}
        self.missing = set()
        self.notes = []
        # whole: every module the slice takes in is taken whole, with every repository module it imports, as an import
        # by a caller runs them (a definition moved to another module, see engine.moved_side)
        self.whole = whole

    @property
    def origin_name(self):
        return self.resolver.origin_name

    def module(self, name):
        if name in self.modules:
            return self.modules[name]
        if name == self.origin_name:
            found = (self.origin_path, self.origin_path.endswith("__init__.py"))
        else:
            found = self.resolver.find(name)
        if found is None:
            return None
        path, is_package = found
        source = self.tree.read(path) if path.endswith(".py") else ""
        module = Module(name, path, is_package, source)
        if module.error:
            self.notes.append({"kind": "syntax_error", "module": name, "path": path, "error": module.error})
        self.modules[name] = module
        self.selected[name] = set(range(len(module.statements))) if self.whole else set()
        parent = name.rpartition(".")[0]
        if parent:
            self.module(parent)
        return module

    def slice(self, origin_path, names, extra=()):
        """The slice of `names` of the module at origin_path, and of each (module name, name) in `extra` (a
        definition moved to another module, a class the inputs are built from)."""
        self.origin_path = origin_path
        module = self.module(self.origin_name)
        for name in names:
            self._select(module, name)
        for module_name, name in extra:
            self._request(module_name, name)
        self._fixpoint()
        return self

    def _select(self, module, name):
        selected = self.selected[module.name]
        before = len(selected)
        if name == "*":
            selected.update(range(len(module.statements)))
        else:
            hits = [i for i, b in enumerate(module.binds) if name in b]
            if not hits:
                hits = [i for i, b in enumerate(module.binds) if "*" in b]
            selected.update(hits)
        return len(selected) != before

    def _fixpoint(self):
        if self.whole:
            return self._whole_fixpoint()
        for _ in range(10000):
            changed = False
            for name in list(self.modules):
                module = self.modules[name]
                selected = self.selected[name]
                bound = set().union(*(module.binds[i] for i in selected)) if selected else set()
                # Standard-library modules the selected code uses: module-level statements that
                # change their state (getcontext().rounding = ..., random.seed(0),
                # json.JSONEncoder.item_separator = ...) change what the selected code does.
                used_stdlib = {module.import_origin[b] for b in bound if b in module.import_origin
                               and self.resolver.kind(module.import_origin[b]) == "stdlib"}
                for i, roots in enumerate(module.mutates):
                    if i in selected:
                        continue
                    if roots & bound or any(module.import_origin.get(r) in used_stdlib for r in roots):
                        selected.add(i)
                        changed = True
                # Interpreter settings (sys.setrecursionlimit(...)): the module is loaded, so they apply.
                if selected:
                    for i in module.settings:
                        if i not in selected:
                            selected.add(i)
                            changed = True
                # Registration by decorator (@register("upper") def _upper, @registry.add class X): the
                # decorated definition fills a table the selected code reads, so it is part of the slice.
                objects = set().union(*(module.binds[i] for i in selected
                                        if isinstance(module.statements[i], (ast.Assign, ast.AnnAssign)))) if selected else set()
                for i, statement in enumerate(module.statements):
                    if i in selected or not isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        continue
                    for decorator in statement.decorator_list:
                        root = decorator_root(decorator)
                        if root is not None and (module.registers.get(root, set()) & bound or root in objects):
                            selected.add(i)
                            changed = True
                            break
                for i in sorted(selected):
                    statement = module.statements[i]
                    for read in self._reads(module, statement):
                        if self._select(module, read):
                            changed = True
                    for target, attribute in self._imports(module, statement):
                        if self._request(target, attribute):
                            changed = True
            if not changed:
                return
        raise RuntimeError("slice did not converge")

    def _reads(self, module, statement):
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return definition_reads(module, statement)
        out = loads(statement)
        for node in ast.walk(statement):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                out |= definition_reads(module, node)
        return out

    def _request(self, name, attribute):
        known = name in self.modules
        target = self.module(name)
        if target is None:
            self.missing.add(name)
            return False
        if self.whole:   # (taken whole when it is first taken in)
            return not known
        if attribute is None:
            return False
        return self._select(target, attribute)

    def _whole_fixpoint(self):
        """A whole slice: each module taken in, then every repository module its statements import (at module level or
        inside a function), until none is left."""
        done = set()
        while True:
            pending = [name for name in self.modules if name not in done]
            if not pending:
                return
            for name in pending:
                done.add(name)
                module = self.modules[name]
                for statement in module.statements:
                    for target in self._imported_modules(module, statement):
                        self._request(target, None)

    def _imported_modules(self, module, statement):
        """The repository modules a statement imports (importlib.import_module with a literal name included)."""
        out = []
        for node in ast.walk(statement):
            dynamic = dynamic_import(node)
            if dynamic and self.resolver.kind(dynamic) == "repo":
                out.append(dynamic)
            elif isinstance(node, ast.Import):
                out += [alias.name for alias in node.names if self.resolver.kind(alias.name) == "repo"]
            elif isinstance(node, ast.ImportFrom):
                source = absolute_module(module.name, module.is_package, node)
                if source is None or (self.resolver.kind(source) != "repo" and source != self.origin_name):
                    continue
                out.append(source)
                out += [f"{source}.{alias.name}" for alias in node.names
                        if alias.name != "*" and self.resolver.find(f"{source}.{alias.name}") is not None]
        return out

    def _module_requests(self, referred, chains):
        """Requests for an alias bound to the module `referred`, from the chains read through it."""
        out = [(referred, None)]
        for chain in chains:
            current = referred
            if not chain:
                out.append((current, "*"))
                continue
            for attribute in chain:
                child = f"{current}.{attribute}"
                if self.resolver.find(child) is not None:
                    out.append((child, None))
                    current = child
                    continue
                out.append((current, attribute))
                break
            else:
                out.append((current, "*"))
        return out

    def _imports(self, module, statement):
        """Requests to other repository modules made by the imports in a statement."""
        requests = []
        selected = [module.statements[i] for i in sorted(self.selected[module.name])]
        scope = ast.Module(body=selected, type_ignores=[])

        def chains(alias):
            return astutil.attribute_chains(scope, alias)

        for node in ast.walk(statement):
            dynamic = dynamic_import(node)
            if dynamic and self.resolver.kind(dynamic) == "repo":
                # importlib.import_module("pkg.mod"): which names get used is not known, so all of them
                parts = dynamic.split(".")
                for i in range(1, len(parts) + 1):
                    requests.append((".".join(parts[:i]), None))
                requests.append((dynamic, "*"))
                continue
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if self.resolver.kind(alias.name) != "repo":
                        continue
                    parts = alias.name.split(".")
                    for i in range(1, len(parts) + 1):
                        requests.append((".".join(parts[:i]), None))
                    if alias.asname:
                        requests += self._module_requests(alias.name, chains(alias.asname))
                    else:
                        requests += self._module_requests(parts[0], chains(parts[0]))
            elif isinstance(node, ast.ImportFrom):
                source = absolute_module(module.name, module.is_package, node)
                if source is None or self.resolver.kind(source) != "repo" and source != self.origin_name:
                    continue
                requests.append((source, None))
                for alias in node.names:
                    if alias.name == "*":
                        requests.append((source, "*"))
                        continue
                    child = f"{source}.{alias.name}"
                    if self.resolver.find(child) is not None:
                        requests += self._module_requests(child, chains(alias.asname or alias.name))
                    else:
                        requests.append((source, alias.name))
        return requests

    def world(self, entry_qualname):
        """The slice as plain data for the runner."""
        modules = {}
        for name, module in self.modules.items():
            selected = self.selected[name]
            lines = module.source.splitlines()
            keep = set()
            for i in selected:
                first, last = astutil.statement_span(module.statements[i])
                keep.update(range(first, last + 1))
            text = "\n".join(line if n in keep else "" for n, line in enumerate(lines, 1))
            bound = set().union(*(module.binds[i] for i in selected)) if selected else set()
            reads = set()
            for i in selected:
                reads |= self._reads(module, module.statements[i])
            builtins_ = set(dir(__builtins__)) if not isinstance(__builtins__, dict) else set(__builtins__)
            unbound = sorted(r for r in reads - bound - builtins_ - {"__name__", "__file__", "__doc__", "__package__", "__spec__", "__loader__", "__path__", "__builtins__"})
            defined = defined_names(module)
            # Unbound names that nothing in the module can bind; not a module dunder (the import system sets
            # __cached__, annotations set __annotations__), nor a name gettext can install among the builtins.
            never_bound = [] if defined is None else [r for r in unbound if r not in defined and r not in GETTEXT_BUILTINS
                                                      and not (r.startswith("__") and r.endswith("__"))]
            modules[name] = {
                "path": module.path,
                "package": module.package,
                "is_package": module.is_package,
                "source": text,
                "statements": len(selected),
                "optional_imports": astutil.optional_import_lines(module.tree),
                "unbound": unbound,
                "never_bound": never_bound,
                "future_annotations": any(isinstance(s, ast.ImportFrom) and s.module == "__future__" and any(a.name == "annotations" for a in s.names) for s in module.statements),
            }
        return {
            "entry": {"module": self.origin_name, "qualname": entry_qualname, "path": self.origin_path},
            "modules": modules,
            "missing_repo_modules": sorted(self.missing),
            "notes": self.notes,
        }


def slice_function(tree, path, qualname):
    """World (plain data) in which `qualname` of the module at `path` can run."""
    top = qualname.split(".")[0]
    slicer = Slicer(tree, path).slice(path, [top])
    return slicer.world(qualname)
