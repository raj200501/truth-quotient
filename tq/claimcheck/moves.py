"""Definitions a change moved from one module to another, paired across the files it touches.

functions.changes compares the two versions of one file, so a definition that leaves its file shows there as
"removed" (and one in a deleted file is not listed at all).  pair() looks for its new version, for a top-level
function and for each method of a class.  A module is found by its name, as an import finds it, not by its
file: a module turned into a package (pkg/m.py to pkg/m/__init__.py) or back, or moved under src/, keeps its
name, whether git shows the file as modified or as deleted and added.

(a) The old module's name still imports in the new version and provides the name at module level: the module
    defines it in its new file, or takes it by an import (`from .b import f`, `from .b import g as f`, a star
    import of a module that exports it), by a plain assignment of a dotted name (`f = b.g`, or `import pkg.b`
    and `f = pkg.b.g`), or through a module-level __getattr__ (PEP 562).  Or the old module no longer provides
    the name, and a package above it whose __init__ re-exported the definition in the old version still
    provides it.  That module is the one callers take the name from in both versions: the check loads it whole,
    as a caller's import does, takes the attribute in each version and calls it (engine.moved_side).  A name
    the module now takes from the standard library or an installed package is not paired, nor is one bound some
    other way (a call, a lambda, a functools.partial, a name bound differently on different paths, or rebound
    by a star import that comes after its binding).
(b) The name is gone from the old module (or the module is gone), the files the change added or modified hold
    exactly one top-level function or class of that name, it is new (not in the old version of its file), no
    other module lost a definition of that name, and its normalized code is the same as the old one's
    (docstrings, comments and formatting aside, decorators included; for a method, the code of its whole
    class).  Callers that import the name from the old module get an error in the new version; the check
    compares the old definition, loaded with its whole old module, with the new one, loaded with its whole new
    module.

Bindings under `if TYPE_CHECKING:` and `if __name__ == "__main__":` do not count (neither runs when the module is
imported).  The methods of a class that moved whole are paired one by one with the methods of the same name in
its new version.  A pair has status "moved", with "moved_from" and "moved_to" ({"path", "qualname"}) and
"moved_via" (how the module callers use still provides the name; "definition only" for rule (b)); its changed
lines are the whole body of each version, as for a method moved up into a base class.  A definition the rules
leave out keeps its "removed" row, with a "reason" when a candidate was found and refused.  The pairing's own work
stops after TIME_LIMIT seconds (the time it waits for files is not counted: a partial clone fetches each file on
its first read); the definitions not looked at by then are refused with that reason.
"""
import ast
import collections
import importlib.util
import re
import time

from . import astutil, functions
from .slicer import STDLIB, Resolver, absolute_module

MAX_DEPTH = 8        # import hops followed from a module to the definition it provides
TIME_LIMIT = 5.0     # seconds the pairing's own work may take for one change (reading files aside)
MODULE_PATH = re.compile(r"^\.*[A-Za-z_]\w*(\.[A-Za-z_]\w*)*$")
COMPOUND = (ast.If, ast.Try, ast.With, ast.For, ast.While) + ((ast.TryStar,) if hasattr(ast, "TryStar") else ())
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
BYTE_ORDER_MARK = "\ufeff"


class TimedTree:
    """A tree whose reads are timed (seconds): the pairing's time limit is for its own work, not for the time a
    file takes to arrive (a partial clone fetches each one from the remote on its first read)."""

    def __init__(self, tree):
        self.tree = tree
        self.seconds = 0.0

    def _timed(self, function, *args):
        began = time.monotonic()
        try:
            return function(*args)
        finally:
            self.seconds += time.monotonic() - began

    def files(self):
        return self._timed(self.tree.files)

    def read(self, path):
        return self._timed(self.tree.read, path)


class Version:
    """One version of the repository: its files parsed on demand, and import resolvers."""

    def __init__(self, tree):
        self.tree = TimedTree(tree)
        self._parsed = {}
        self._resolvers = {}

    def parse(self, path):
        """(module AST, None), or (None, why) when the file is missing ("missing") or cannot be read (why completes
        "the file ...")."""
        if path not in self._parsed:
            source = self.tree.read(path)
            if source is None:
                self._parsed[path] = (None, "missing")
            elif source.startswith(BYTE_ORDER_MARK):   # (the check would not parse it either)
                self._parsed[path] = (None, "starts with a byte-order mark (the checker does not read such a file)")
            else:
                try:
                    self._parsed[path] = (ast.parse(source), None)
                except (SyntaxError, ValueError, RecursionError) as error:
                    self._parsed[path] = (None, f"does not parse ({type(error).__name__}: {error})")
        return self._parsed[path]

    def resolver(self, origin):
        """The import resolver the slicer uses for a module at `origin` (see slicer.Resolver)."""
        if origin not in self._resolvers:
            self._resolvers[origin] = Resolver(self.tree, origin)
        return self._resolvers[origin]


class Found:
    """What a module gives for a name, as far as reading the code tells.

    kind: "definition" (node, a def or class statement in the file at path, module module), "module" (module, a
    module of the repository), "external" (module, outside the repository), "absent" (module, which the
    repository's files do not hold although its name says it is one of them), "getattr" (the module at path has a
    module-level __getattr__ and binds the name nowhere), "missing", "unparsable", or "other" (detail says what).
    how: the first step from the module asked ("definition", "import", "assignment", "star import")."""

    def __init__(self, kind, path=None, module=None, node=None, how=None, detail=None):
        self.kind, self.path, self.module, self.node, self.how, self.detail = kind, path, module, node, how, detail

    def key(self):
        return (self.kind, self.path, self.module, getattr(self.node, "lineno", None))

    def via(self, how):
        return Found(self.kind, self.path, self.module, self.node, how, self.detail)


def guarded(test):
    """Whether an `if` test keeps its body from running when the module is imported: TYPE_CHECKING (or
    typing.TYPE_CHECKING), or __name__ == "__main__"."""
    if (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"):
        return True
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
        sides = [test.left, test.comparators[0]]
        return (any(isinstance(s, ast.Name) and s.id == "__name__" for s in sides)
                and any(isinstance(s, ast.Constant) and s.value == "__main__" for s in sides))
    return False


def _bindings_in(statement, name):
    if isinstance(statement, COMPOUND):
        out = []
        if isinstance(statement, (ast.For, ast.While)) and name in astutil.target_names(getattr(statement, "target", None)):
            out.append(statement)
        if isinstance(statement, ast.With) and any(item.optional_vars is not None and name in astutil.target_names(item.optional_vars)
                                                   for item in statement.items):
            out.append(statement)
        fields = ("orelse",) if isinstance(statement, ast.If) and guarded(statement.test) else ("body", "orelse", "finalbody")
        for field in fields:
            for inner in getattr(statement, field, None) or []:
                out += _bindings_in(inner, name)
        for handler in getattr(statement, "handlers", None) or []:
            if handler.name == name:
                out.append(handler)
            for inner in handler.body:
                out += _bindings_in(inner, name)
        return out
    return [statement] if name in astutil.binds(statement) else []


def bindings(body, name):
    """(index in body, statement) of the statements that bind `name` at module level (inside if, try, with and
    loops too, not inside definitions), the bodies of `if TYPE_CHECKING:` and `if __name__ == "__main__":` left out."""
    return [(index, found) for index, statement in enumerate(body) for found in _bindings_in(statement, name)]


def binding_statements(body, name):
    """The statements at module level that bind `name` (see bindings)."""
    return [statement for _, statement in bindings(body, name)]


def is_star(statement):
    return isinstance(statement, ast.ImportFrom) and any(a.name == "*" for a in statement.names)


def dotted(node):
    """["pkg", "b", "g"] for the expression pkg.b.g, or None for anything but a dotted name."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.insert(0, node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return [node.id] + parts
    return None


def exported(tree, name):
    """Whether `from module import *` takes `name`: True or False, or None when the checker cannot tell (an __all__
    that is computed, or changed after it is set).  Listed in a literal __all__, or, without one, not private."""
    literal, unknown = None, False
    for statement in tree.body:
        targets = statement.targets if isinstance(statement, ast.Assign) else \
            [statement.target] if isinstance(statement, (ast.AnnAssign, ast.AugAssign)) else []
        if not any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
            continue
        value = getattr(statement, "value", None)
        if literal is None and not isinstance(statement, ast.AugAssign) and isinstance(value, (ast.List, ast.Tuple)) \
                and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in value.elts):
            literal = [e.value for e in value.elts]
        else:
            unknown = True
    for node in ast.walk(tree):   # __all__.append(...), __all__.extend(...)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                and node.func.value.id == "__all__":
            unknown = True
    if unknown:
        return None
    if literal is not None:
        return name in literal
    return not name.startswith("_")


def import_source(module_name, is_package, node):
    """(absolute name of the module an ImportFrom node imports from, None), or (None, why) for a relative import
    Python refuses: one that goes beyond the top-level package."""
    if not node.level:
        return node.module, None
    package = module_name if is_package else module_name.rpartition(".")[0]
    parts = package.split(".") if package else []
    if node.level > len(parts):
        return None, "a relative import beyond the top-level package (Python raises ImportError there)"
    base = parts[:len(parts) - (node.level - 1)]
    if node.module:
        base = base + node.module.split(".")
    return ".".join(base), None


def statement_text(statement):
    kinds = {ast.Assign: "an assignment", ast.AnnAssign: "an annotated assignment", ast.AugAssign: "an augmented assignment",
             ast.Delete: "a del statement", ast.For: "a for loop", ast.While: "a while loop", ast.With: "a with statement",
             ast.ExceptHandler: "an except clause"}
    text = kinds.get(type(statement), type(statement).__name__)
    if isinstance(statement, (ast.Assign, ast.AnnAssign)) and statement.value is not None:
        value = statement.value
        text += (" of a call" if isinstance(value, ast.Call) else " of a lambda" if isinstance(value, ast.Lambda)
                 else f" of {type(value).__name__.lower()}" if not dotted(value) else "")
    return f"{text} (line {statement.lineno})"


def overloads(statements):
    """The implementation among the statements that bind a name, when they are typing.overload stubs followed by it
    (each stub decorated with overload, the last one not), else None."""
    if len(statements) < 2 or not all(isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) for s in statements):
        return None

    def is_overload(node):
        return any((isinstance(d, ast.Name) and d.id == "overload") or (isinstance(d, ast.Attribute) and d.attr == "overload")
                   for d in node.decorator_list)

    *stubs, last = statements
    return last if all(is_overload(s) for s in stubs) and not is_overload(last) else None


def provided(version, resolver, module_name, name, depth=0):
    """How the module `module_name` of a version provides `name` at module level (a Found)."""
    if depth > MAX_DEPTH:
        return Found("other", module=module_name, detail="a chain of imports too long to follow")
    found = resolver.find(module_name)
    if found is None:
        return Found("missing", module=module_name)
    path, is_package = found
    if not path.endswith(".py"):   # a directory without __init__.py (a namespace package)
        sub = f"{module_name}.{name}"
        return Found("module", module=sub) if resolver.find(sub) is not None else Found("missing", module=module_name)
    tree, why = version.parse(path)
    if tree is None and why == "missing":   # (a file a working copy deleted)
        return Found("missing", module=module_name)
    if tree is None:
        return Found("unparsable", path=path, module=module_name, detail=why)
    pairs = bindings(tree.body, name)
    if not pairs:
        return unbound(version, resolver, module_name, path, is_package, tree, name, depth)
    statements = [statement for _, statement in pairs]
    implementation = overloads(statements)
    if implementation is not None:
        statements = [implementation]
    results = [bound(version, resolver, module_name, path, is_package, statement, name, depth) for statement in statements]
    last = max(index for index, _ in pairs)
    for statement in tree.body[last + 1:]:   # a star import after the last binding can rebind the name
        if is_star(statement):
            later = star_result(version, resolver, module_name, path, is_package, statement, name, depth)
            if later is not None:
                results.append(later)
                statements.append(statement)
    if all(r.key() == results[0].key() for r in results[1:]):
        return results[0]
    lines = ", ".join(str(s.lineno) for s in statements[:4])
    return Found("other", path=path, module=module_name, detail=f"{path} binds {name} in more than one way (lines {lines})")


def bound(version, resolver, module_name, path, is_package, statement, name, depth):
    """What one statement that binds `name` at module level gives for it."""
    if isinstance(statement, DEFINITIONS):
        return Found("definition", path=path, module=module_name, node=statement, how="definition")
    if isinstance(statement, ast.ImportFrom) and not is_star(statement):
        alias = next(a for a in statement.names if (a.asname or a.name) == name)
        source, why = import_source(module_name, is_package, statement)
        if source is None:
            return Found("other", path=path, module=module_name, detail=f"{path} imports {name} by {why} (line {statement.lineno})")
        return imported(version, resolver, source, alias.name, depth, relative=bool(statement.level)).via("import")
    if isinstance(statement, ast.Import):
        alias = next(a for a in statement.names if (a.asname or a.name.split(".")[0]) == name)
        return module_named(resolver, alias.name if alias.asname else alias.name.split(".")[0]).via("import")
    if isinstance(statement, (ast.Assign, ast.AnnAssign)) and statement.value is not None and dotted(statement.value) \
            and (isinstance(statement, ast.AnnAssign) or (len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name))):
        return attribute_path(version, resolver, module_name, dotted(statement.value), depth).via("assignment")
    return Found("other", path=path, module=module_name, detail=f"{path} binds {name} by {statement_text(statement)}")


def module_named(resolver, name):
    if resolver.kind(name) == "repo":
        return Found("module", module=name)
    return outside(resolver, name)


def outside(resolver, name, relative=False):
    """What an import of a module the repository's files do not hold gives: the standard library or an installed
    package, or, for a relative import or a module of one of the repository's own packages, a file the version
    lacks (one the change leaves out, such as a file git does not track)."""
    top = name.split(".")[0]
    if relative or (top not in STDLIB and resolver.find(top) is not None):
        return Found("absent", module=name, detail=f"{name}, which is not a file of the new version (a file the change "
                                                   "leaves out, such as one git does not track?)")
    where = "the standard library module" if top in STDLIB else "the installed package"
    return Found("external", module=name, detail=f"{where} {name}")


def imported(version, resolver, source, original, depth, relative=False):
    """What `from source import original` gives."""
    if resolver.kind(source) != "repo":
        return outside(resolver, source, relative)
    found = provided(version, resolver, source, original, depth + 1)
    if found.kind == "missing":
        sub = f"{source}.{original}"
        if resolver.find(sub) is not None:
            return Found("module", module=sub)
        return Found("other", module=source, detail=f"{source} does not define {original}")
    return found


def attribute_path(version, resolver, module_name, parts, depth):
    """What the dotted name `parts` (read in module_name) gives."""
    current = provided(version, resolver, module_name, parts[0], depth + 1)
    for attribute in parts[1:]:
        if current.kind == "module":
            following = provided(version, resolver, current.module, attribute, depth + 1)
            if following.kind == "missing":
                sub = f"{current.module}.{attribute}"
                following = (Found("module", module=sub) if resolver.find(sub) is not None
                             else Found("other", module=current.module, detail=f"{current.module} does not define {attribute}"))
            current = following
        elif current.kind == "external":
            current = outside(resolver, f"{current.module}.{attribute}")
        elif current.kind in ("missing", "other", "absent", "unparsable"):
            return current
        else:
            return Found("other", module=module_name, detail=f"an attribute of {'.'.join(parts[:parts.index(attribute)])}")
    return current


def star_result(version, resolver, module_name, path, is_package, statement, name, depth):
    """What a star import gives for `name`: a Found, or None when it does not give it."""
    source, why = import_source(module_name, is_package, statement)
    if source is None:
        return Found("other", path=path, module=module_name, detail=f"{path} has {why} (line {statement.lineno})")
    if resolver.kind(source) != "repo":
        return Found("other", path=path, module=module_name,
                     detail=f"{path} may take {name} from its star import of {source}, outside the repository")
    found = provided(version, resolver, source, name, depth + 1)
    if found.kind == "missing":
        return None
    source_path = (resolver.find(source) or (None,))[0]
    source_tree = version.parse(source_path)[0] if source_path and source_path.endswith(".py") else None
    takes = True if source_tree is None else exported(source_tree, name)
    if takes is None:
        return Found("other", path=path, module=module_name,
                     detail=f"{path} takes names from {source} by a star import, and {source} computes or changes its __all__")
    return found.via("star import") if takes else None


def unbound(version, resolver, module_name, path, is_package, tree, name, depth):
    """What a module gives for a name no statement of it binds: a star import's, its __getattr__'s, a submodule."""
    results = []
    for statement in tree.body:
        if is_star(statement):
            found = star_result(version, resolver, module_name, path, is_package, statement, name, depth)
            if found is not None:
                results.append(found)
    if results:
        if all(r.key() == results[0].key() for r in results[1:]):
            return results[0]
        return Found("other", path=path, module=module_name, detail=f"{path} may take {name} from more than one star import")
    if any(isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name == "__getattr__" for s in tree.body):
        return Found("getattr", path=path, module=module_name, how="module __getattr__")
    if is_package and resolver.find(f"{module_name}.{name}") is not None:
        return Found("module", module=f"{module_name}.{name}")
    return Found("missing", path=path, module=module_name)


def forwarded(version, resolver, found, name):
    """The definitions a module-level __getattr__ may return for `name`: the definitions of `name` that the
    repository modules the module names (imported anywhere in it, or written as a string) provide."""
    tree, _ = version.parse(found.path)
    is_package = found.path.endswith("__init__.py")
    package = found.module if is_package else found.module.rpartition(".")[0]
    candidates = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            source = absolute_module(found.module, is_package, node)
            if source:
                candidates.add(source)
                candidates |= {f"{source}.{a.name}" for a in node.names if a.name != "*"}
        elif isinstance(node, ast.Import):
            candidates |= {a.name for a in node.names}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and MODULE_PATH.match(node.value):
            text = node.value
            if text.startswith("."):
                try:
                    text = importlib.util.resolve_name(text, package)   # string arithmetic only: nothing is imported
                except (ImportError, ValueError):
                    continue
            candidates.add(text)
    out = {}
    for candidate in sorted(candidates):
        if candidate == found.module or resolver.find(candidate) is None:
            continue
        result = provided(version, resolver, candidate, name, 1)
        if result.kind == "definition":
            out[result.key()] = result
    return list(out.values())


def class_member(class_node, rest):
    """The method `rest` ("m", "Inner.m", "p.setter") of a class node, or None."""
    defs = functions.definitions(ast.Module(body=[class_node], type_ignores=[]))
    return defs.get(f"{class_node.name}.{rest}")


def top_level(tree):
    """(functions, classes): name -> node of a module's top-level defs and classes."""
    funcs = {s.name: s for s in tree.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))}
    classes = {s.name: s for s in tree.body if isinstance(s, ast.ClassDef)}
    return funcs, classes


def module_name(version, path):
    return version.resolver(path).place(path)[1]


class Pairing:
    """The state of one pairing: both versions, the files the change touches, and what moved where."""

    def __init__(self, old_tree, new_tree, changed, rows, deadline=None):
        self.old, self.new = Version(old_tree), Version(new_tree)
        self.status = {path: status for status, path in changed if path.endswith(".py")}
        self.rows = rows
        self.deadline = time.monotonic() + TIME_LIMIT if deadline is None else deadline
        self.old_defs = {}       # path -> qualname -> node, in the old version of modified and deleted files
        self.old_top = {}        # path -> (functions, classes) in the old version
        self.new_top = {}        # path -> (functions, classes) in the new version of added and modified files
        self.gone = []           # (path, qualname) of definitions that left their file
        self.lost = collections.Counter()   # top-level name -> modules that lost a definition of it
        self.named = collections.defaultdict(list)   # name -> [(path, node, new)]: top-level functions and classes of
        # the added and modified files' new version; new: not in the old version of the same file
        for path, status in sorted(self.status.items()):
            if status in ("M", "D"):
                tree, _ = self.old.parse(path)
                if tree is not None:
                    self.old_defs[path] = functions.definitions(tree)
                    self.old_top[path] = top_level(tree)
            if status in ("A", "M"):
                tree, _ = self.new.parse(path)
                if tree is not None:
                    self.new_top[path] = top_level(tree)
        for path, status in sorted(self.status.items()):
            if path not in self.old_defs:
                continue
            if status == "D":
                self.gone += [(path, q) for q in self.old_defs[path]]
            else:
                self.gone += [(path, r["qualname"]) for r in rows.get(path, []) if r.get("status") == "removed" and r.get("qualname")]
            new_funcs, new_classes = self.new_top.get(path, ({}, {}))
            old_funcs, old_classes = self.old_top[path]
            self.lost.update(n for n in old_funcs if n not in new_funcs)
            self.lost.update(n for n in old_classes if n not in new_classes)
        for path, (funcs, classes) in sorted(self.new_top.items()):
            old_funcs, old_classes = self.old_top.get(path, ({}, {})) if self.status[path] == "M" else ({}, {})
            for name, node in funcs.items():
                self.named[name].append((path, node, name not in old_funcs))
            for name, node in classes.items():
                self.named[name].append((path, node, name not in old_classes))
        self.aliases = []   # [old path, old name, new path, new name, through]: classes moved, for building inputs
        self._where = {}    # (old path, top-level name) -> (provider path, provider module, Found) or None: see where
        self._same = {}     # (old path, name, new path) -> whether the two top-level definitions are the same code
        self._homes = {}    # old path -> (module name, its file in the new version or None)

    def out_of_time(self):
        """Whether the pairing's own work has run past its deadline (the time spent reading files does not count)."""
        return time.monotonic() - self.old.tree.seconds - self.new.tree.seconds > self.deadline

    # -- where the old module's name went --------------------------------------------------------------------
    def home(self, path):
        """(the old file's module name, the file that name imports in the new version, or None)."""
        if path not in self._homes:
            name = module_name(self.old, path)
            found = self.new.resolver(path).find(name) if name else None
            self._homes[path] = (name, found[0] if found else None)
        return self._homes[path]

    def providers(self, path, name):
        """(file in the new version, module name) of the modules to ask for `name`, in order: the old module (by name)
        if the new version still has it, then the packages above it whose __init__ re-exported the old module's
        definition of `name` in the old version and that the new version still has."""
        module, new_path = self.home(path)
        out = [(new_path, module)] if new_path else []
        old_funcs, old_classes = self.old_top.get(path, ({}, {}))
        old_node = old_funcs.get(name) or old_classes.get(name)
        if old_node is None or not module:
            return out
        old_resolver, new_resolver = self.old.resolver(path), self.new.resolver(path)
        parts = module.split(".")
        for end in range(len(parts) - 1, 0, -1):
            package = ".".join(parts[:end])
            before, after = old_resolver.find(package), new_resolver.find(package)
            if not before or not after or not before[0].endswith(".py") or not after[0].endswith(".py"):
                continue
            found = provided(self.old, old_resolver, package, name)
            if found.kind == "definition" and found.path == path and found.node.lineno == old_node.lineno:
                out.append((after[0], package))
        return out

    def where(self, path, top):
        """(provider file, provider module, what it gives) for the first module of providers() that still provides the
        top-level name, or None."""
        if (path, top) not in self._where:
            self._where[(path, top)] = None
            resolver = self.new.resolver(path)
            for provider, module in self.providers(path, top):
                found = provided(self.new, resolver, module, top)
                if found.kind != "missing":
                    self._where[(path, top)] = (provider, module, found)
                    break
        return self._where[(path, top)]

    def same(self, path, old_node, new_path, new_node):
        """Whether two top-level definitions are the same code (astutil.normalized_dump: docstrings, comments and
        formatting aside; decorators count)."""
        key = (path, old_node.name, new_path, new_node.name)
        if key not in self._same:
            self._same[key] = astutil.normalized_dump(old_node) == astutil.normalized_dump(new_node)
        return self._same[key]

    def find(self, path, qualname):
        """The moved row for one definition that left its file, a "removed" row with a reason, or None (no candidate)."""
        top, _, rest = qualname.partition(".")
        old_node = self.old_defs[path][qualname]
        old_funcs, old_classes = self.old_top[path]
        if (top in old_funcs) == bool(rest) or (rest and top not in old_classes):
            return None
        where = self.where(path, top)
        if where is not None:
            provider, module, found = where
            if found.kind == "definition" and found.path == path:
                return None   # its file still defines it: a method removed from a class that stayed (functions.changes)
            return self.provided_row(path, qualname, old_node, provider, module, found)
        return self.unique_row(path, qualname, old_node)

    def refuse(self, qualname, reason):
        return {"qualname": qualname, "status": "removed", "reason": reason}

    def provided_row(self, path, qualname, old_node, provider, module, found):
        """Case (a): `module` (the old module, by name, or a package above it) still provides the name."""
        top, _, rest = qualname.partition(".")
        own = module == self.home(path)[0]
        where = (provider if provider == path else f"{module} (now {provider})") if own else f"{provider} (which re-exported it)"
        if found.kind == "getattr":
            definitions = forwarded(self.new, self.new.resolver(path), found, top)
            if len(definitions) != 1:
                return self.refuse(qualname, f"{where} forwards {top} through a module-level __getattr__, and the checker found "
                                             f"{len(definitions) or 'no'} definition{'' if len(definitions) == 1 else 's'} of it "
                                             "in the modules it names, so it cannot tell which one the new version gives")
            target, how = definitions[0], "module __getattr__"
        elif found.kind == "definition":
            target, how = found, found.how
            if own and found.path == provider:
                how = f"definition, in the module's new file {provider}"
        elif found.kind == "external":
            return self.refuse(qualname, f"{where} now takes {top} from {found.detail}: not a moved definition")
        elif found.kind == "absent":
            return self.refuse(qualname, f"{where} now takes {top} from {found.detail}")
        elif found.kind == "module":
            return self.refuse(qualname, f"{where} now binds {top} to the module {found.module}")
        elif found.kind == "unparsable":
            return self.refuse(qualname, f"{where} now takes {top} from {found.path}, which {found.detail}")
        else:
            return self.refuse(qualname, f"{where} provides {top} in a way the checker does not follow: {found.detail}")
        node = target.node
        if rest:
            if not isinstance(node, ast.ClassDef):
                return self.refuse(qualname, f"{where} gives a {type(node).__name__} for the class {top}")
            member = class_member(node, rest)
            if member is None:
                return self.refuse(qualname, f"the class {top} that {where} gives ({target.path}) does not define {rest}")
            new_qualname = f"{node.name}.{rest}"
        else:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return self.refuse(qualname, f"{where} gives a class for the function {top}")
            member, new_qualname = node, node.name
        through = {"path": provider, "name": top, "module": module}
        return self.row(path, qualname, old_node, target.path, new_qualname, member,
                        how if own else f"{how}, re-exported by {provider}", through)

    def candidate(self, top, rest):
        """(new path, node, None) for the one definition named `top` that case (b) may pair with, or (None, None, why
        not) when there is one but it does not qualify, or (None, None, None) when there is none."""
        named = self.named.get(top, [])
        if not named:
            return None, None, None
        what = "class" if rest else "function"
        if len(named) > 1:
            places = ", ".join(p for p, _, _ in named[:4]) + (", ..." if len(named) > 4 else "")
            return None, None, (f"{len(named)} definitions named {top} in the files the change added or modified ({places}): "
                                "which one it moved to is ambiguous")
        new_path, node, new = named[0]
        if self.lost[top] > 1:
            return None, None, f"{self.lost[top]} modules lost a definition named {top}: which one moved to {new_path} is ambiguous"
        if not new:
            return None, None, (f"the only definition named {top} in the files the change added or modified, in {new_path}, "
                                "was there before the change: not a moved definition")
        if isinstance(node, ast.ClassDef) != bool(rest):
            return None, None, f"the only new definition named {top}, in {new_path}, is not a {what}"
        return new_path, node, None

    def unique_row(self, path, qualname, old_node):
        """Case (b): the name is gone; exactly one definition of it in the files the change added or modified, new, and
        the same code as the old one."""
        top, _, rest = qualname.partition(".")
        what = "class" if rest else "function"
        new_path, node, why = self.candidate(top, rest)
        if new_path is None:
            return self.refuse(qualname, why) if why else None
        old_top = self.old_top[path][1 if rest else 0][top]
        if rest:
            member = class_member(node, rest)
            if member is None:
                return self.refuse(qualname, f"the class {top} moved to {new_path} does not define {rest} there")
        else:
            member = node
        if functions.signature(old_node)["positional"] != functions.signature(member)["positional"]:
            return self.refuse(qualname, f"the new {what} {top} in {new_path} takes other positional parameters")
        if not self.same(path, old_top, new_path, node):
            return self.refuse(qualname, f"the new {what} {top} in {new_path} is not the same code as the old one (docstrings, "
                                         "comments and formatting aside): a definition the old module no longer provides is "
                                         "paired only with an unchanged copy of it")
        row = self.row(path, qualname, old_node, new_path, f"{node.name}.{rest}" if rest else node.name, member, "definition only", None)
        row["similarity"] = 1.0
        return row

    def row(self, path, qualname, old_node, new_path, new_qualname, new_node, via, through):
        out = {"qualname": qualname, "new_qualname": new_qualname, "status": "moved", "old": old_node, "new": new_node,
               "changed_old": functions.body_lines(old_node), "changed_new": functions.body_lines(new_node),
               "moved_from": {"path": path, "qualname": qualname}, "moved_to": {"path": new_path, "qualname": new_qualname},
               "moved_via": via, "aliases": self.aliases}
        if through:
            out["through"] = through
        return out

    def class_aliases(self):
        """Where each class that left its module is now, for building inputs in the new version (see
        runtime.World.resolve): one that a package above its old module re-exported and still provides (through
        that package), or one that moved by rule (b).  A class the old module, by name, still provides needs none."""
        for path, (old_funcs, old_classes) in sorted(self.old_top.items()):
            new_classes = self.new_top.get(path, ({}, {}))[1]
            for name, node in sorted(old_classes.items()):
                if self.out_of_time():
                    return
                if name in new_classes:
                    continue
                where = self.where(path, name)
                if where is not None:
                    provider, module, found = where
                    if module != self.home(path)[0] and found.kind == "definition":
                        self.aliases.append([path, name, provider, name, True])
                    continue
                new_path, new_node, _ = self.candidate(name, "class")
                if new_path is not None and self.same(path, node, new_path, new_node):
                    self.aliases.append([path, name, new_path, new_node.name, False])


def pair(old_tree, new_tree, changed, rows, deadline=None):
    """Pair the definitions the change moved to another file.  `changed`: [(status, path)] of the change's files
    ("M" modified, "A" added, "D" deleted; others ignored); `rows`: {path: functions.changes rows} of modified
    files, changed in place: a "removed" row a pair accounts for becomes the "moved" row, and one refused gets a
    reason.  Deleted files get rows too, for their moved definitions and refused candidates only.  Returns rows."""
    pairing = Pairing(old_tree, new_tree, changed, rows, deadline)
    if not pairing.gone:
        return rows
    try:
        pairing.class_aliases()
    except (Exception, RecursionError):   # inputs of those classes then cannot be built in the new version: never a difference
        pairing.aliases[:] = []
    found = {}
    for path, qualname in pairing.gone:
        if pairing.out_of_time():
            row = pairing.refuse(qualname, f"not looked at: the pairing of moved definitions ran out of its time limit "
                                           f"({TIME_LIMIT:g} seconds for the change)")
        else:
            try:
                row = pairing.find(path, qualname)
            except RecursionError:
                row = pairing.refuse(qualname, "the imports are nested too deeply to follow")
            except Exception as error:   # a shape of code the pairing does not expect: not paired, and said so
                row = pairing.refuse(qualname, f"the checker could not follow where it went ({type(error).__name__}: {error})")
        if row is not None:
            found[(path, qualname)] = row
    # Where the change moved definitions from and to (module names and files), for every pair and every class moved
    # by rule (b): what the comparison reads as one place (engine.moved_names), shared by the pairs.
    places = set()
    for (path, _), row in found.items():
        if row["status"] == "moved":
            to = row["moved_to"]["path"]
            places.add((pairing.home(path)[0], module_name(pairing.new, to), path, to))
    for old_path, _, new_path, _, through in pairing.aliases:
        if not through:
            places.add((pairing.home(old_path)[0], module_name(pairing.new, new_path), old_path, new_path))
    places = [list(place) for place in sorted(places) if all(place)]
    for row in found.values():
        if row["status"] == "moved":
            row["places"] = places
    # The new definition of a pair is part of its row: a modified file's "added" row for it goes.
    destinations = {(r["moved_to"]["path"], r["moved_to"]["qualname"]) for r in found.values() if r["status"] == "moved"}
    for path, status in sorted(pairing.status.items()):
        if status == "M" and path in rows:
            rows[path] = [found.get((path, r.get("qualname")), r) if r.get("status") == "removed" else r for r in rows[path]
                          if not (r.get("status") == "added" and (path, r.get("qualname")) in destinations)]
        elif status == "D":
            mine = [row for (p, _), row in sorted(found.items(), key=lambda kv: kv[0]) if p == path]
            if mine:
                rows[path] = mine
    return rows


def plan(old_tree, new_tree, changed, deadline=None):
    """{path: change rows} for the change's Python files: functions.changes for modified files, with definitions
    moved between files paired (see pair).  Added files have no rows; deleted files only rows of what moved."""
    rows = {}
    for status, path in changed:
        if status == "M" and path.endswith(".py"):
            old_source, new_source = old_tree.read(path), new_tree.read(path)
            if old_source is not None and new_source is not None:
                rows[path] = functions.changes(old_source, new_source)
    return pair(old_tree, new_tree, changed, rows, deadline)


def changed_files(old_tree, new_tree):
    """[(status, path)] of the Python files that differ between two trees (for trees held in memory)."""
    old_files, new_files = old_tree.files(), new_tree.files()
    out = []
    for path in sorted(old_files | new_files):
        if not path.endswith(".py"):
            continue
        if path not in new_files:
            out.append(("D", path))
        elif path not in old_files:
            out.append(("A", path))
        elif old_tree.read(path) != new_tree.read(path):
            out.append(("M", path))
    return out
