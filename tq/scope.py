"""Local and global scope of each change, for a reviewer.

For every top-level function, method and class a change touches, `tq scope`
reports:

- **Local scope**: what the changed code reads, transitively. Repository
  functions, classes and module-level code are graph nodes; third-party and
  standard-library names are listed by name; names it cannot resolve (dynamic
  access, star imports, undefined names) are listed as unresolved.
  The *slice hash* is a Merkle hash over the closure: each node's hash over a
  canonical form of its AST (comments, line moves, and the differences between
  the ASTs of Python 3.11, 3.12 and 3.13 do not count), plus the external and
  unresolved names.
- **Global scope**: what reads the changed code. Callers resolved through
  names and imports, direct and transitive, with the tests among them, kept apart
  from *possible* callers that only call a method of the same name on an object
  whose type is unknown.
- **Rewrite status**: the equality label of a `tq optimize` rewrite, only for a
  function whose record is current and that the change does not edit. The
  record is certificate.json for the Lean-proved prefix rule and
  check-record.json for the heap rule, which has no Lean proof.
- **Concurrent changes**: other worktrees of this local clone, and new commits
  on one --upstream ref, that edit the same code, code it reads, or code that
  reads it.

Resolution is static and incomplete. Python can reach code through getattr,
registries, monkey-patching and C extensions, and some static shapes are not
followed either: super() calls, attribute chains through `import a.b`, a later
top-level assignment to a name a def binds. An import inside a try or if block
is not followed; the name it binds is listed as unresolved. docs/SCOPE.md lists
these gaps; the report does not mark where they occur. Files that cannot be
parsed are listed as not analysed.

The analysis reads code without running it, with one exception: to tell
whether a function with a tq optimize guard is the generated template, it calls
optimize.recognize(), whose extractor can run that function's fallback body or
fast branch, and the rank helpers they call, on small inputs (docs/SCOPE.md,
"Code it runs").

A `tq optimize` record holds its function's slice; `--check-certificate`
re-hashes that slice and the files around it (`Index.certificate_slice`), so an
edit elsewhere in the repository does not make the record stale, and an edit
inside it names what changed.
"""
from __future__ import annotations

import argparse
import ast
import builtins
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

from .merkle import compare, digest, list_worktrees, snapshot_commit, snapshot_worktree

SCHEMA = "tq-scope-v3"
SLICE_FORMAT = "tq-slice-v3"
# Versions on which the canonical AST form was compared: the same code gives the same hash on each.
CANONICAL_PYTHONS = ("3.11", "3.12", "3.13")
# Builtins of every version above: 3.13 adds two names, which 3.11 and 3.12 would otherwise list as undefined, so
# the same code would get another slice hash there.
BUILTINS = frozenset(dir(builtins)) | {"PythonFinalizationError", "_IncompleteInputError"} | {
    "__name__", "__file__", "__doc__", "__spec__", "__package__", "__path__", "__builtins__", "__loader__",
    "__annotations__", "__dict__"}
DYNAMIC = {"getattr", "setattr", "globals", "locals", "vars", "exec", "eval", "__import__", "import_module"}
# Channels through which a change that preserves values can still reach its callers.
UNMODELED_CHANNELS = ["running time and memory", "object identity of the result", "exceptions outside the checked domain",
                      "order and number of calls into callbacks such as key functions",
                      "anything reached through code the slice lists as unresolved"]
REWRITE = "tq optimize rewrite"
UNVERIFIED = "guard pattern found, not verified"
VALUES_EQUAL = "values equal to the original inside the checked scope; callers can still see the unmodeled channels"


def _python():
    return f"{sys.version_info.major}.{sys.version_info.minor}"


class _Mark(str):
    """A structural token of the canonical form, kept apart from field values on the work stack."""


def _text_pieces(values):
    """The parts of an f-string with adjacent text merged and empty text dropped (Python 3.12 adds an empty
    piece at the end of a format spec such as `{a:>{b}}`; 3.11 and 3.13 do not)."""
    pieces = []
    for value in values:
        if isinstance(value, ast.Constant) and type(value.value) is str:
            if pieces and isinstance(pieces[-1], str):
                pieces[-1] += value.value
            elif value.value:
                pieces.append(value.value)
        else:
            pieces.append(value)
    return [ast.Constant(value=p) if isinstance(p, str) else p for p in pieces if p != ""]


def _canonical(tree):
    """Tokens of an AST with no positions, no field whose value is None or an empty list, f-string text pieces
    merged, and text (identifiers and str constants) given by its code points.

    ast.dump gives different text for the same code on Python 3.11, 3.12 (adds type_params and empty format-spec
    pieces) and 3.13 (omits empty fields), so it is not hashed. Nor is repr() of text: it escapes the characters
    that the running Python's Unicode database does not call printable, and 3.11, 3.12 and 3.13 have Unicode 14.0,
    15.0 and 15.1 ('\\U0001f6dc' is escaped on 3.11 only). Built with an explicit stack: deep expressions do not
    recurse.
    """
    tokens, stack = [], [tree]
    while stack:
        item = stack.pop()
        if isinstance(item, _Mark):
            tokens.append(item)
        elif isinstance(item, ast.AST):
            tokens.append(type(item).__name__ + "(")
            stack.append(_Mark(")"))
            for name in reversed(item._fields):
                value = getattr(item, name, None)
                if isinstance(item, ast.JoinedStr) and name == "values" and value:
                    value = _text_pieces(value)
                if value is not None and not (isinstance(value, list) and not value):
                    stack += [value, _Mark(name + "=")]
        elif isinstance(item, list):
            tokens.append("[")
            stack.append(_Mark("]"))
            stack.extend(reversed(item))
        elif isinstance(item, str):
            tokens.append("str:" + item.encode("utf-8", "surrogatepass").hex())
        else:
            tokens.append(f"{type(item).__name__}:{item!r}")
    return tokens


def _hash(node):
    return hashlib.sha256("\0".join(_canonical(node)).encode()).hexdigest()


def _import_time(statements):
    """The statements a module runs when imported: function and method bodies dropped, everything else kept
    (module-level code, class bodies, decorators, defaults and signatures)."""
    kept = []
    for stmt in statements:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            stmt = type(stmt)(**{**{name: getattr(stmt, name, None) for name in stmt._fields}, "body": []})
        elif isinstance(stmt, ast.ClassDef):
            stmt = ast.ClassDef(**{**{name: getattr(stmt, name, None) for name in stmt._fields},
                                   "body": _import_time(stmt.body)})
        kept.append(stmt)
    return kept


def is_test(node_id):
    path, _, name = node_id.partition("::")
    parts = PurePosixPath(path).parts
    leaf = parts[-1] if parts else ""
    return (any(p in {"test", "tests", "testing"} for p in parts[:-1]) or leaf.startswith("test_")
            or leaf.endswith("_test.py") or name.split(".")[-1].startswith("test_"))


@dataclass
class Node:
    id: str
    kind: str                    # function | method | class | class-body | module
    line: int
    own_hash: str
    names: set = field(default_factory=set)          # free names read (builtins included)
    attrs: set = field(default_factory=set)          # (base name, attribute) reads on free names
    self_attrs: set = field(default_factory=set)     # self.x / cls.x inside methods
    called_attrs: set = field(default_factory=set)   # x.method(...) calls on any object
    dynamic: set = field(default_factory=set)
    owner: str | None = None                         # class qualname for methods
    guard: str | None = None                         # helper of a leading `if _tq_<f>_...(...)` (top-level functions)


_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _parts(node):
    """A def, lambda or comprehension as (parts evaluated where it stands, parts evaluated in the scope it opens)."""
    if isinstance(node, _FUNCTIONS):
        args = node.args
        here = [*args.defaults, *(d for d in args.kw_defaults if d is not None)]
        if isinstance(node, ast.Lambda):
            return here, [node.body]
        parameters = [*args.posonlyargs, *args.args, args.vararg, *args.kwonlyargs, args.kwarg]
        here += [*node.decorator_list, *getattr(node, "type_params", []),
                 *(p.annotation for p in parameters if p is not None and p.annotation is not None)]
        return here + ([node.returns] if node.returns else []), node.body
    first, *rest = node.generators
    inner = [first.target, *first.ifs, *(part for g in rest for part in (g.target, g.iter, *g.ifs))]
    return [first.iter], inner + ([node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt])


def _bound(node):
    """(names the scope of a def, lambda or comprehension binds, names it declares global).

    A def or lambda binds its parameters, a comprehension its loop targets. Scopes nested in it bind their own
    names, except that `:=` inside a comprehension binds in the function around it; a class inside it binds
    class attributes, not names of the function.
    """
    bound, declared = set(), set()
    if isinstance(node, _FUNCTIONS):
        args = node.args
        bound |= {p.arg for p in (*args.posonlyargs, *args.args, args.vararg, *args.kwonlyargs, args.kwarg) if p}
    stack = list(_parts(node)[1])
    while stack:
        child = stack.pop()
        if isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
            bound.add(child.id)
        elif isinstance(child, (ast.Import, ast.ImportFrom)):
            bound |= {(a.asname or a.name).split(".")[0] for a in child.names}
        elif isinstance(child, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and child.name:
            bound.add(child.name)
        elif isinstance(child, ast.MatchMapping) and child.rest:
            bound.add(child.rest)
        elif isinstance(child, ast.Global):
            declared |= set(child.names)
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(child.name)
        if isinstance(child, ast.ClassDef):
            stack += [*child.bases, *child.keywords, *child.decorator_list]
        elif isinstance(child, _FUNCTIONS):
            stack += _parts(child)[0]
        elif isinstance(child, _COMPREHENSIONS):
            stack += [part for g in child.generators for part in (g.iter, *g.ifs)]
            stack += [child.key, child.value] if isinstance(child, ast.DictComp) else [child.elt]
        else:
            stack.extend(ast.iter_child_nodes(child))
    return bound - declared, declared


def _reads(node, in_method):
    """Free names (builtins are dropped later, and only where the module does not bind the name), attribute
    reads, self/cls attributes, called method names and dynamic access.

    A name is free where no def, lambda or comprehension around the read binds it, so a comprehension variable or
    a lambda parameter does not hide a module name that the function reads elsewhere. A class body binds nothing
    here: it falls back to the module's names, so reads in it stay free.
    """
    names, attrs, self_attrs, called, dynamic = set(), set(), set(), set(), set()
    work = [(node, frozenset())]
    while work:
        child, local = work.pop()
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load) and child.id not in local:
            names.add(child.id)
        elif isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name):
            base = child.value.id
            if in_method and base in {"self", "cls"}:
                self_attrs.add(child.attr)
            elif base not in local:
                attrs.add((base, child.attr))
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Attribute):
                called.add(child.func.attr)
                if child.func.attr == "import_module":
                    dynamic.add("import_module")
            elif isinstance(child.func, ast.Name) and child.func.id in DYNAMIC:
                dynamic.add(child.func.id)
        if isinstance(child, (*_FUNCTIONS, *_COMPREHENSIONS)):
            here, inner = _parts(child)
            bound, declared = _bound(child)
            work += [(part, local) for part in here]
            work += [(part, (local - declared) | bound) for part in inner]
        else:
            work += [(part, local) for part in ast.iter_child_nodes(child)]
    return names, attrs, self_attrs, called, dynamic


def _guard_call(function):
    """The helper a function calls in a leading `if _tq_<name>_...(...):`, the shape tq optimize writes."""
    for item in function.body[:2]:
        if (isinstance(item, ast.If) and isinstance(item.test, ast.Call) and isinstance(item.test.func, ast.Name)
                and item.test.func.id.startswith(f"_tq_{function.name}_")):
            return item.test.func.id
    return None


@dataclass
class Module:
    path: str
    name: str
    nodes: dict                  # qualname -> Node ("<module>" for module-level code)
    bindings: dict               # local name -> ("def", qualname) | ("assign",) | ("import", module, attr|None)
    star: list
    error: str | None = None     # why the file is not in the graph ("does not parse: ..."), else None
    error_kind: str | None = None
    error_line: int | None = None
    block_imports: set = field(default_factory=set)   # names an import inside a try, if or other block binds


def _import_base(statement, package):
    """The module a `from ... import` statement reads, with relative imports resolved; None above the root."""
    if not statement.level:
        return statement.module
    parts = package.split(".") if package else []
    keep = len(parts) - statement.level + 1
    return ".".join(parts[:keep] + ([statement.module] if statement.module else [])) if keep >= 0 else None


def _block_imports(statement, package):
    """(names, star-import sources) of the imports inside a module-level block (try, if, with, for, ...), not
    counting those inside a def, lambda or class in it. They are not followed."""
    names, star, stack = set(), [], [statement]
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names if a.name != "*"}
            if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
                star.append(_import_base(node, package) or "")
        elif not isinstance(node, (*_FUNCTIONS, ast.ClassDef)):
            stack.extend(ast.iter_child_nodes(node))
    return names, star


def parse_module(path, name, raw):
    """One module's nodes and bindings; a file that cannot be parsed or hashed is returned empty, with the reason."""
    try:
        return _parse_module(path, name, raw)
    except SyntaxError as exc:
        return Module(path, name, {}, {}, [], f"does not parse: {exc.msg} (line {exc.lineno})", "does not parse",
                      exc.lineno)
    except (ValueError, RecursionError, MemoryError) as exc:
        return Module(path, name, {}, {}, [], f"could not be analysed: {type(exc).__name__}: {exc}"[:300],
                      "could not be analysed")


def _parse_module(path, name, raw):
    tree = ast.parse(raw, filename=path)
    package = name if path.endswith("__init__.py") else name.rpartition(".")[0]
    nodes, bindings, star, block_imports = {}, {}, [], set()
    init_statements = []

    def add_function(fn, qualname, kind, owner=None):
        # Decorators, defaults and annotations are read where the def stands; the body sees the parameters.
        names, attrs, self_attrs, called, dynamic = _reads(fn, kind == "method")
        nodes[qualname] = Node(f"{path}::{qualname}", kind, fn.lineno, _hash(fn), names, attrs,
                               self_attrs, called, dynamic, owner, _guard_call(fn) if kind == "function" else None)

    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add_function(stmt, stmt.name, "function")
            bindings[stmt.name] = ("def", stmt.name)
        elif isinstance(stmt, ast.ClassDef):
            header = ast.ClassDef(name=stmt.name, bases=stmt.bases, keywords=stmt.keywords,
                                  decorator_list=stmt.decorator_list, type_params=getattr(stmt, "type_params", []),
                                  body=[s for s in stmt.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))])
            names, attrs, _, called, dynamic = _reads(header, False)
            # Two nodes per class: the body (bases, decorators, class attributes), which every method reads, and
            # the class as a whole, which reads the body and the special methods (code that uses the class runs
            # them). Other methods count only for code that names them.
            header_hash = _hash(header)
            nodes[f"{stmt.name}.<body>"] = Node(f"{path}::{stmt.name}.<body>", "class-body", stmt.lineno, header_hash,
                                                names, attrs, set(), called, dynamic, stmt.name)
            nodes[stmt.name] = Node(f"{path}::{stmt.name}", "class", stmt.lineno, header_hash)
            for item in stmt.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add_function(item, f"{stmt.name}.{item.name}", "method", stmt.name)
            bindings[stmt.name] = ("def", stmt.name)
        else:
            init_statements.append(stmt)
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    if alias.asname:
                        bindings[alias.asname] = ("import", alias.name, None)
                    else:
                        top = alias.name.split(".")[0]
                        bindings[top] = ("import", top, None)
            elif isinstance(stmt, ast.ImportFrom):
                base = _import_base(stmt, package)
                for alias in stmt.names:
                    if alias.name == "*":
                        star.append(base or "")
                    elif base is not None:
                        bindings[alias.asname or alias.name] = ("import", base, alias.name)
            else:
                for child in ast.walk(stmt):
                    if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
                        bindings.setdefault(child.id, ("assign",))
                    elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        bindings.setdefault(child.name, ("assign",))
                imported, starred = _block_imports(stmt, package)
                block_imports |= imported
                star += starred
    module_body = ast.Module(body=init_statements, type_ignores=[])
    names, attrs, _, called, dynamic = _reads(module_body, False)
    nodes["<module>"] = Node(f"{path}::<module>", "module", 1, _hash(module_body), names, attrs, set(), called, dynamic)
    return Module(path, name, nodes, bindings, star, block_imports=block_imports)


def module_names(paths):
    """Dotted name for each .py path: walk up while the parent directory is a package."""
    files = set(paths)
    names = {}
    for path in paths:
        parts = list(PurePosixPath(path).with_suffix("").parts)
        i = len(parts) - 1
        while i > 0 and "/".join(parts[:i]) + "/__init__.py" in files:
            i -= 1
        dotted = parts[i:]
        if dotted and dotted[-1] == "__init__":
            dotted = dotted[:-1]
        if dotted:
            names[path] = ".".join(dotted)
    return names


class Index:
    """Lazily parsed static graph of one tree (a worktree on disk or a commit)."""

    def __init__(self, root: Path, files: list[str], commit: str | None = None):
        self.root, self.commit = root, commit
        self.paths = sorted(p for p in files if p.endswith(".py"))
        self.names = module_names(self.paths)
        by_name = {}
        for path, name in self.names.items():
            by_name.setdefault(name, []).append(path)
        self.module_path = {n: ps[0] for n, ps in by_name.items() if len(ps) == 1}
        self.ambiguous = {n: ps for n, ps in by_name.items() if len(ps) > 1}
        self.modules: dict[str, Module] = {}
        self._edges: dict[str, tuple] = {}
        self._resolved: dict[str, tuple] = {}
        self._reverse = None
        self._batch = None

    def raw(self, path):
        if self.commit is None:
            return (self.root / path).read_bytes()
        if self._batch is None:
            self._batch = subprocess.Popen(["git", "-C", str(self.root), "cat-file", "--batch"],
                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._batch.stdin.write(f"{self.commit}:{path}\n".encode())
        self._batch.stdin.flush()
        header = self._batch.stdout.readline().split()
        if len(header) < 3:
            raise FileNotFoundError(path)
        data = self._batch.stdout.read(int(header[2]))
        self._batch.stdout.read(1)
        return data

    def close(self):
        if self._batch:
            self._batch.stdin.close()
            self._batch.wait()
            self._batch = None

    def module(self, path):
        if path not in self.modules:
            name = self.names.get(path, path)
            try:
                raw = self.raw(path)
            except OSError as exc:
                self.modules[path] = Module(path, name, {}, {}, [], f"could not be read: {exc}", "could not be read")
            else:
                self.modules[path] = parse_module(path, name, raw)
        return self.modules[path]

    def not_analysed(self):
        """Files parsed so far that are not in the graph, with the reason."""
        return {path: module.error for path, module in sorted(self.modules.items()) if module.error}

    def node(self, node_id):
        path, _, qualname = node_id.partition("::")
        if path not in self.names and path not in self.paths:
            return None
        return self.module(path).nodes.get(qualname)

    # -- resolution ---------------------------------------------------------
    def _symbol(self, module_name, attr, seen, notes=None):
        """Resolve module_name.attr to ("node", id) | ("external", name) | ("unresolved", why).

        Also adds to `notes` the reason when the module may rebind attr through an import inside a block. A file
        that is not analysed is named with the kind of failure only: parser messages differ between Python
        versions, and the reason is part of the slice hash (the full message is under not_analysed)."""
        if (module_name, attr) in seen:
            return ("unresolved", f"import cycle at {module_name}.{attr}")
        seen = seen | {(module_name, attr)}
        if attr is None:
            path = self.module_path.get(module_name)
            if path:
                module = self.module(path)
                if module.error:
                    return ("unresolved", f"{module_name}: {path} {module.error_kind}")
                return ("node", f"{path}::<module>")
            if module_name in self.ambiguous:
                return ("unresolved", f"ambiguous module {module_name}")
            return ("external", module_name)
        submodule = self.module_path.get(f"{module_name}.{attr}")
        path = self.module_path.get(module_name)
        if path is None:
            if submodule:
                return ("node", f"{submodule}::<module>")
            if module_name in self.ambiguous:
                return ("unresolved", f"ambiguous module {module_name}")
            return ("external", f"{module_name}.{attr}")
        module = self.module(path)
        if module.error:
            return ("unresolved", f"{module_name}.{attr}: {path} {module.error_kind}")
        binding = module.bindings.get(attr)
        blocked = f"{module_name}.{attr} is imported inside a block (try, if, ...) in {path}, which is not followed"
        if binding is None:
            if submodule:
                return ("node", f"{submodule}::<module>")
            if attr in module.block_imports:
                return ("unresolved", blocked)
            if module.star:
                return ("unresolved", f"{attr} may come from a star import in {path}")
            return ("unresolved", f"{module_name} has no top-level {attr}")
        if attr in module.block_imports and notes is not None:
            notes.add(blocked)
        if binding[0] == "def":
            return ("node", f"{path}::{binding[1]}")
        if binding[0] == "assign":
            return ("node", f"{path}::<module>")
        return self._symbol(binding[1], binding[2], seen, notes)

    def _is_submodule(self, module_name, attr):
        """True when `from module_name import attr` imports a repository submodule, not a name."""
        if f"{module_name}.{attr}" not in self.module_path:
            return False
        path = self.module_path.get(module_name)
        return path is None or attr not in self.module(path).bindings or \
            self.module(path).bindings[attr][0] == "import"

    def _star_may_bind(self, module, name, depth=0):
        """Whether a star import in the module may bind the name: it imports from outside the repository (whose
        names are not read) or from a file that cannot be parsed, or from a repository module that binds it."""
        for source in module.star:
            path = self.module_path.get(source)
            if path is None:
                return True
            other = self.module(path)
            if other.error or name in other.bindings or name in other.block_imports or (
                    other.star and (depth >= 8 or self._star_may_bind(other, name, depth + 1))):
                return True
        return False

    @staticmethod
    def _special(qualname):
        leaf = qualname.rpartition(".")[2]
        return leaf.startswith("__") and leaf.endswith("__")

    def _bases(self, class_id, depth=0):
        """Repository classes that a class body reads (its bases, as far as static names show)."""
        if depth > 8:
            return []
        body = class_id + ".<body>"
        found = []
        for dep in sorted(self._names(body)[0]):
            target = self.node(dep)
            if target is not None and target.kind == "class" and dep != class_id:
                found.append(dep)
                found += self._bases(dep, depth + 1)
        return found

    def _method(self, class_id, attr):
        """The method attr of a class, looked up through its repository base classes."""
        for candidate in [class_id, *self._bases(class_id)]:
            path, _, qualname = candidate.partition("::")
            if f"{qualname}.{attr}" in self.module(path).nodes:
                return {f"{path}::{qualname}.{attr}"}
        return set()

    def _names(self, node_id):
        """Name and import resolution only: (deps, external, unresolved) as sets, cached."""
        if node_id in self._resolved:
            return self._resolved[node_id]
        node = self.node(node_id)
        if node is None:
            return set(), set(), set()
        path = node_id.partition("::")[0]
        module = self.module(path)
        deps, external, unresolved = set(), set(), set()

        def take(result):
            kind, value = result
            (deps if kind == "node" else external if kind == "external" else unresolved).add(value)

        module_attrs = {}
        for name in node.names:
            binding = module.bindings.get(name)
            if name in module.block_imports:
                # Not followed, and not the builtin of the same name either (`try: from .r import key as min`).
                unresolved.add(f"{name} is imported inside a block (try, if, ...) in {path}, which is not followed")
                if binding is None:
                    continue
            if binding is None:
                if name in BUILTINS or name in DYNAMIC:
                    # A builtin, unless a star import may rebind it. The module's own bindings came first, so
                    # `def format` or `import rank_key as min` is an edge like any other name.
                    if module.star and self._star_may_bind(module, name):
                        unresolved.add(f"{name} may come from a star import")
                elif module.star:
                    unresolved.add(f"{name} may come from a star import")
                else:
                    unresolved.add(f"undefined name {name}")
            elif binding[0] == "def":
                deps.add(f"{path}::{binding[1]}")
            elif binding[0] == "assign":
                deps.add(f"{path}::<module>")
            elif binding[2] is None:
                module_attrs[name] = binding[1]
            elif self._is_submodule(binding[1], binding[2]):
                module_attrs[name] = f"{binding[1]}.{binding[2]}"   # from pkg import submodule
            else:
                take(self._symbol(binding[1], binding[2], frozenset(), unresolved))
        for base, attr in node.attrs:
            if base in module_attrs:
                take(self._symbol(module_attrs[base], attr, frozenset(), unresolved))
        for name, target in module_attrs.items():
            if not any(base == name for base, _ in node.attrs):
                take(self._symbol(target, None, frozenset()))
        self._resolved[node_id] = (deps, external, unresolved)
        return self._resolved[node_id]

    def edges(self, node_id):
        """(repository node ids, external names, unresolved reasons) that a node reads directly."""
        if node_id in self._edges:
            return self._edges[node_id]
        node = self.node(node_id)
        if node is None:
            return (), (), ()
        path = node_id.partition("::")[0]
        module = self.module(path)
        resolved = self._names(node_id)
        deps, external, unresolved = set(resolved[0]), set(resolved[1]), set(resolved[2])
        if node.kind == "method":
            owner = node.owner
            deps.add(f"{path}::{owner}.<body>")
            for attr in node.self_attrs:
                deps |= self._method(f"{path}::{owner}", attr)
        if node.kind == "class":
            # Using a class runs its body and its special methods; other methods count only for readers
            # that name them (below).
            qualname = node_id.partition("::")[2]
            deps |= {f"{path}::{q}" for q, n in module.nodes.items()
                     if n.owner == qualname and (n.kind == "class-body" or self._special(q))}
        named = set(node.called_attrs) | {attr for _, attr in node.attrs}
        for dep in list(deps):
            target = self.node(dep)
            if target is not None and target.kind == "class" and dep != node_id:
                for attr in named:
                    deps |= self._method(dep, attr)
        for name in node.dynamic:
            unresolved.add(f"dynamic access through {name}()")
        deps.discard(node_id)
        self._edges[node_id] = (tuple(sorted(deps)), tuple(sorted(external)), tuple(sorted(unresolved)))
        return self._edges[node_id]

    def slice(self, node_id):
        """Transitive local scope of a node, with its Merkle hash."""
        members, external, unresolved, stack = {}, set(), set(), [node_id]
        while stack:
            current = stack.pop()
            if current in members:
                continue
            node = self.node(current)
            if node is None:
                unresolved.add(f"missing node {current}")
                continue
            members[current] = node.own_hash
            deps, ext, unres = self.edges(current)
            external |= set(ext)
            unresolved |= set(unres)
            stack.extend(d for d in deps if d not in members)
        return {"node": node_id, "format": SLICE_FORMAT, "python": _python(),
                "hash": digest([SLICE_FORMAT, sorted(members.items()), sorted(external), sorted(unresolved)]),
                "members": dict(sorted(members.items())), "external": sorted(external),
                "unresolved": sorted(unresolved)}

    def file_hash(self, path, form):
        """Hash of one file: "import-time code" drops function and method bodies, "whole file" keeps them.
        Comments do not count; a file that cannot be parsed is hashed byte for byte."""
        try:
            raw = self.raw(path)
        except OSError:
            return "missing"
        try:
            tree = ast.parse(raw, filename=path)
            return _hash(ast.Module(body=_import_time(tree.body), type_ignores=[]) if form == "import-time code"
                         else tree)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return "bytes " + hashlib.sha256(raw).hexdigest()

    def certificate_slice(self, node_id, read_files=()):
        """The slice of a function a tq optimize record covers, plus what can change its result without changing a
        member.

        For each file that holds a member: its import-time code (module-level statements, class bodies,
        decorators, signatures), where a later top-level rebinding such as `rank_key = other` shows. For each
        other file the extractor read (package __init__.py files, or a file the slice failed to reach): the
        whole file. Bodies of functions outside the slice still do not count.
        """
        result = self.slice(node_id)
        holding = {member.partition("::")[0] for member in result["members"]}
        context = {}
        for path in sorted(holding | set(read_files)):
            form = "import-time code" if path in holding else "whole file"
            context[f"{path} ({form})"] = self.file_hash(path, form)
        result["read_files"] = sorted(set(read_files))
        result["context"] = context
        result["hash"] = digest([SLICE_FORMAT, "certificate", result["hash"], sorted(context.items())])
        return result

    def all_nodes(self):
        for path in self.paths:
            for node in self.module(path).nodes.values():
                yield node

    def reverse(self):
        if self._reverse is None:
            reverse = {}
            for node in self.all_nodes():
                for dep in self.edges(node.id)[0]:
                    reverse.setdefault(dep, set()).add(node.id)
            self._reverse = reverse
        return self._reverse

    def callers(self, node_id):
        """Every resolved reader of a node: direct, and transitive by breadth-first search.

        A class's readers include those of its body: its own methods read the body (class attributes, bases,
        decorators), not the class node.
        """
        reverse = self.reverse()
        node = self.node(node_id)
        starts = [node_id] + ([f"{node_id}.<body>"] if node is not None and node.kind == "class" else [])
        seen, frontier, depth = set(starts), list(starts), {}
        direct = sorted({reader for start in starts for reader in reverse.get(start, ())} - seen)
        level = 0
        module_level = []
        while frontier:
            level += 1
            following = []
            for current in frontier:
                for reader in reverse.get(current, ()):
                    if reader not in seen:
                        seen.add(reader)
                        depth[reader] = level
                        # Module-level code that names the change (a registration, a constant) is reported,
                        # but the walk does not continue to every reader of that module's other names.
                        if reader.endswith("::<module>"):
                            module_level.append(reader)
                        else:
                            following.append(reader)
            frontier = following
        transitive = sorted(depth, key=lambda n: (depth[n], n))
        tests = [n for n in transitive if is_test(n)]
        by_depth = {}
        for n in transitive:
            by_depth[depth[n]] = by_depth.get(depth[n], 0) + 1
        return {"direct": direct, "transitive_count": len(transitive), "by_depth": by_depth,
                "module_level": sorted(module_level),
                "transitive": [{"node": n, "depth": depth[n]} for n in transitive],
                "tests": tests, "test_count": len(tests)}

    def possible_callers(self, node_id):
        """Readers that call a method of the same name on an object whose type is not resolved."""
        node = self.node(node_id)
        if node is None or node.kind != "method":
            return {"count": 0, "nodes": []}
        name = node_id.rpartition(".")[2]
        hits = sorted(n.id for n in self.all_nodes() if name in n.called_attrs and n.id != node_id
                      and node_id not in self.edges(n.id)[0])
        return {"count": len(hits), "nodes": hits,
                "why": f"calls .{name}(...) on an object whose type static resolution does not know"}


def changed_nodes(before: Index, after: Index, paths):
    """Node-level changes between two trees for the given .py paths.

    A file whose worktree copy cannot be parsed (or that is deleted, and could not be parsed at the base) is one
    row ("does not parse", or "could not be analysed"): its nodes are not compared, so they are not reported as
    removed or added. A file that could not be parsed at the base but parses now is analysed as it is now: each
    of its nodes is a row, "not compared" with the base, with the reason.
    """
    rows = []
    for path in sorted(p for p in paths if p.endswith(".py")):
        sides = [("base", before.module(path) if path in before.paths else None),
                 ("worktree", after.module(path) if path in after.paths else None)]
        broken = [(side, module) for side, module in sides if module is not None and module.error]
        current = sides[1][1]
        if broken and (current is None or current.error):
            rows.append({"node": path, "change": broken[-1][1].error_kind, "kind": "file",
                         "line": broken[-1][1].error_line or 1,
                         "reason": "; ".join(f"{side}: {module.error}" for side, module in broken)})
            continue
        if broken:
            rows += [{"node": f"{path}::{qualname}", "change": "not compared", "kind": node.kind, "line": node.line,
                      "reason": f"base: {broken[0][1].error}"}
                     for qualname, node in sorted(current.nodes.items()) if not qualname.endswith(".<body>")]
            continue
        old = sides[0][1].nodes if sides[0][1] else {}
        new = sides[1][1].nodes if sides[1][1] else {}
        for qualname in sorted(set(old) | set(new)):
            if qualname.endswith(".<body>"):
                continue   # reported through the class node, which carries the same hash
            o, n = old.get(qualname), new.get(qualname)
            if o and n and o.own_hash == n.own_hash:
                continue
            change = "added" if o is None else "removed" if n is None else "modified"
            rows.append({"node": f"{path}::{qualname}", "change": change, "kind": (n or o).kind,
                         "line": (n or o).line})
    return rows


def _check_certificates(root, snapshot, paths):
    """check_certificate and optimize.recognize() for each tq optimize record given with --certificate
    (certificate.json for the prefix rule, check-record.json for the heap rule)."""
    checks = []
    for path in paths:
        try:
            record = json.loads(Path(path).read_text())
            node = record["slice"]["node"]
            result = check_certificate(Path(path), root)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            checks.append({"record": str(path), "node": None, "rule": None, "basis": None, "status": "unknown",
                           "reasons": [f"cannot check this record: {type(exc).__name__}: {exc}"],
                           "recognized": None})
            continue
        file, _, function = node.partition("::")
        checks.append({"record": str(path), "node": node, "rule": record.get("rule"), "basis": record.get("basis"),
                       "status": result["status"], "reasons": result["reasons"],
                       "recognized": _recognized(root, snapshot, file, function, record.get("mode") == "sliced")})
    return checks


def _recognized(root, snapshot, path, function, sliced=True):
    """The rule of the tq optimize template the function matches (optimize.recognize), or None."""
    from .optimize import recognize
    from .python_subset import SourceView
    try:
        template = recognize(SourceView(root, snapshot, sliced=sliced), path, function)
    except Exception:          # recognize() refuses by returning None; anything else is also no match
        return None
    return template["rule"] if template else None


def rewrite_status(after, node_id, checks, edited, recognized=None):
    """The equality label only for a function with a current tq optimize record, recognized as the generated
    template, that this change does not edit: the record compares the rewrite with the function's own fallback
    body, not with the version before the change. The label carries the record's basis: a Lean proof for the
    prefix rule, heapq's documented contract and differential tests for the heap rule."""
    node = after.node(node_id)
    mine = [c for c in checks if c["node"] == node_id]
    if node is None or not node.guard:
        if not mine:
            return {"kind": "none", "meaning": "no proof or check recorded; every caller may see a change"}
        return {"kind": "none", "meaning": "the function has no tq optimize guard in this worktree, so the record "
                                           "does not describe it; every caller may see a change",
                "reasons": [f"record {c['record']} is {c['status']}" for c in mine]}
    for check in mine:
        if check["status"] == "current" and check["recognized"] and check["recognized"] == check["rule"] \
                and not edited:
            return {"kind": REWRITE, "rule": check["rule"], "basis": check.get("basis"), "record": check["record"],
                    "meaning": VALUES_EQUAL, "unmodeled_channels": UNMODELED_CHANNELS}
    reasons = []
    if edited:
        reasons.append("this change edits the function; a record compares the guarded rewrite with its own "
                       "fallback body, not with the code before this change")
    if not mine:
        reasons.append("no tq optimize record for this function was given (--certificate)")
    for check in mine:
        if check["status"] != "current":
            reasons.append(f"record {check['record']} is {check['status']}"
                           + (f": {'; '.join(check['reasons'])}" if check["reasons"] else ""))
        if check["recognized"] != check["rule"]:
            reasons.append(f"optimize.recognize() finds {check['recognized'] or 'no'} template, the record "
                           f"says {check['rule']}")
    template = mine[0]["recognized"] if mine else recognized
    return {"kind": UNVERIFIED, "guard": node.guard,
            "template": f"recognized ({template} rule)" if template else "not recognized",
            "reasons": reasons,
            "meaning": "the function calls a helper named like a tq optimize guard; nothing checked here shows "
                       "that it returns the original's values"}


def _tree_changes(root, base, target_root=None, target_ref=None, exclusions=()):
    """Changed .py paths and node rows of a worktree or ref relative to base."""
    before_snapshot = snapshot_commit(root, base, exclusions)
    if target_ref is not None:
        after_snapshot = snapshot_commit(root, target_ref, exclusions)
        after = Index(root, list(after_snapshot.files), target_ref)
    else:
        after_snapshot = snapshot_worktree(target_root, exclusions)
        after = Index(target_root, list(after_snapshot.files))
    before = Index(root, list(before_snapshot.files), base)
    changes = compare(before_snapshot, after_snapshot)
    paths = changes["added"] + changes["deleted"] + changes["modified"]
    try:
        rows = changed_nodes(before, after, paths)
    finally:
        before.close()
        after.close()
    return changes, rows


def _git(root, *args, check=True):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=check).stdout.strip()


def _overlap(nodes, theirs):
    """(node, their change) for each of our nodes that the other side changed; a file that does not parse on
    either side overlaps every node in it."""
    for node in sorted(nodes):
        path = node.partition("::")[0]
        if node in theirs:
            yield node, theirs[node]
        elif path in theirs:                       # their copy of the file does not parse
            yield node, theirs[path]
        elif "::" not in node:                     # our copy does not parse
            yield from ((other, change) for other, change in sorted(theirs.items())
                        if other.partition("::")[0] == node)


def concurrent_changes(root, ours, upstream, exclusions):
    """Edits in other worktrees of this clone (committed or not), and new commits on one upstream ref, since a
    common base. Clones elsewhere, unpushed work and other branches are not seen."""
    sources = []
    head = _git(root, "rev-parse", "HEAD")
    for tree in list_worktrees(root):
        path = Path(tree.get("worktree", ""))
        if not path.exists() or path.resolve() == root.resolve() or "bare" in tree:
            continue
        their_head = tree.get("HEAD")
        base = _git(root, "merge-base", head, their_head, check=False) if their_head else ""
        if not base:
            continue
        _, rows = _tree_changes(root, base, target_root=path, exclusions=exclusions)
        sources.append({"source": f"worktree {path}", "branch": tree.get("branch", "(detached)").removeprefix("refs/heads/"),
                        "since": base, "rows": rows})
    if upstream:
        base = _git(root, "merge-base", head, upstream)
        _, rows = _tree_changes(root, base, target_ref=upstream, exclusions=exclusions)
        sources.append({"source": f"upstream {upstream}", "since": base, "rows": rows})
    overlaps = []
    for source in sources:
        theirs = {row["node"]: row["change"] for row in source["rows"]}
        for change in ours:
            for relation, nodes in [("edits the same code", {change["node"]}),
                                    ("edits code this change reads", set(change["local"]["members"]) - {change["node"]}),
                                    ("edits code that reads this change",
                                     {c["node"] for c in change["global"]["transitive"]})]:
                for node, their_change in _overlap(nodes, theirs):
                    overlaps.append({"change": change["node"], "source": source["source"],
                                     "branch": source.get("branch"), "relation": relation, "node": node,
                                     "their_change": their_change})
    return [{k: v for k, v in s.items() if k != "rows"} | {"changed_nodes": len(s["rows"])} for s in sources], overlaps


def scope(root: Path, base: str, upstream: str | None, exclusions=(), records=()):
    """The full report; every list in it is complete (report.md shortens them, report.json does not)."""
    commit = _git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}")
    before_snapshot = snapshot_commit(root, commit, exclusions)
    after_snapshot = snapshot_worktree(root, exclusions)
    before = Index(root, list(before_snapshot.files), commit)
    after = Index(root, list(after_snapshot.files))
    changes = compare(before_snapshot, after_snapshot)
    paths = changes["added"] + changes["deleted"] + changes["modified"]
    rows = changed_nodes(before, after, paths)
    if rows:
        for path in after.paths:      # the whole graph is read anyway; this makes not_analysed complete
            after.module(path)
    checks = _check_certificates(root, after_snapshot, records)
    edited = {row["node"] for row in rows}
    out = []
    for row in rows:
        node_id = row["node"]
        if row["kind"] == "file":
            entry = {**row, "local": {"before_hash": None, "after_hash": None, "members": [], "external": [],
                                      "unresolved": [row["reason"]]},
                     "global": {"direct": [], "transitive": [], "transitive_count": 0, "by_depth": {},
                                "module_level": [], "tests": [], "test_count": 0,
                                "note": "Not analysed: its nodes, what they read and what reads them are unknown"},
                     "possible_callers": {"count": 0, "nodes": []},
                     "rewrite_status": {"kind": "none", "meaning": "the file was not analysed"}}
            out.append(entry)
            continue
        if row["change"] == "removed":
            local = before.slice(node_id)
            leaf = node_id.rpartition("::")[2].split(".")[-1]
            readers = [n.id for n in after.all_nodes()
                       if any(u.endswith(f" {leaf}") for u in after.edges(n.id)[2])]
            entry = {**row, "local": {"before_hash": local["hash"], "after_hash": None,
                                      "members": list(local["members"]), "external": local["external"],
                                      "unresolved": local["unresolved"]},
                     "global": {"direct": [], "transitive": [], "transitive_count": 0, "by_depth": {},
                                "module_level": [], "tests": [], "test_count": 0, "still_named_by": readers,
                                "note": "Removed: readers that still name it now fail to resolve"},
                     "possible_callers": {"count": 0, "nodes": []},
                     "rewrite_status": {"kind": "none", "meaning": "no proof or check recorded; every caller may "
                                                                   "see a change"}}
        else:
            local = after.slice(node_id)
            before_hash = before.slice(node_id)["hash"] if row["change"] == "modified" else None
            entry = {**row, "local": {"before_hash": before_hash, "after_hash": local["hash"],
                                      "members": list(local["members"]), "external": local["external"],
                                      "unresolved": local["unresolved"]},
                     "global": after.callers(node_id),
                     "possible_callers": after.possible_callers(node_id)}
            node = after.node(node_id)
            recognized = None
            if node is not None and node.guard and not any(c["node"] == node_id for c in checks):
                recognized = _recognized(root, after_snapshot, *node_id.split("::", 1))
            entry["rewrite_status"] = rewrite_status(after, node_id, checks, True, recognized)
        out.append(entry)
    for check in checks:
        if check["node"]:
            touched = check["node"] in edited or check["node"].partition("::")[0] in edited
            check["edited_by_this_change"] = touched
            check["rewrite_status"] = rewrite_status(after, check["node"], checks, touched)
    # Code whose own text is unchanged but whose local scope changed through something it reads.
    reached = {}
    for entry in out:
        for item in entry["global"]["transitive"]:
            if item["node"] not in edited:
                reached.setdefault(item["node"], []).append(entry["node"])
    sources, overlaps = concurrent_changes(root, out, upstream, exclusions)
    not_analysed = after.not_analysed()
    before.close()
    after.close()
    return {"schema": SCHEMA, "worktree": str(root), "base": commit, "files": changes,
            "unmodeled_files": [p for p in paths if not p.endswith(".py")],
            "not_analysed": not_analysed,
            "changes": out, "indirectly_affected": {"count": len(reached), "nodes": dict(sorted(reached.items()))},
            "records": checks,
            "concurrent": {"sources": sources, "overlaps": overlaps,
                           "seen": "other worktrees of this local clone, and --upstream if given; not other clones, "
                                   "unpushed work elsewhere, other branches or open pull requests"},
            "limits": ["Static resolution: names, imports, self/cls attributes and class membership. Calls through "
                       "getattr, registries, decorators that replace functions, monkey-patching, C extensions and "
                       "attributes of objects of unknown type are not edges; the last are listed as possible callers.",
                       "Known gaps that are not marked where they occur: super() calls, attribute chains through "
                       "`import a.b`, a later top-level assignment to a name a def binds, base classes taken in sorted "
                       "order rather than method resolution order, and class attributes that name a class taken as "
                       "base classes (docs/SCOPE.md). An import inside a try, if or other block is not followed; the "
                       "names it binds are listed as unresolved.",
                       "Third-party and standard-library code is listed by name, not hashed; a version change there "
                       "does not change a slice hash.",
                       "A slice hash covers code, not data, configuration or environment."]}


def _cut(items, limit):
    return items if limit is None else items[:limit]


def _kind(change):
    if change["kind"] == "file":
        return f"file that {change['change']}"
    if change["change"] == "not compared":
        return f"{change['kind']} not compared with the base"
    return f"{change['change']} {change['kind']}"


def markdown(report, limit):
    """report.md: every list cut to `limit` items, with the number left out."""
    lines = [f"# Scope of the changes in `{Path(report['worktree']).name}` since `{report['base'][:10]}`", ""]
    changes = report["changes"]
    if not changes:
        lines += ["No Python function, method, class or module-level code changed.", ""]
    else:
        lines += ["| Change | Kind | Local scope (reads) | Global scope (read by) | Tests reached | Rewrite | Concurrent |",
                  "|---|---|---|---|---|---|---|"]
        for c in changes:
            conflicts = sum(o["change"] == c["node"] for o in report["concurrent"]["overlaps"])
            g = c["global"]
            status = c["rewrite_status"]
            label = f"tq optimize ({status['rule']})" if status["kind"] == REWRITE else status["kind"]
            lines.append(f"| `{c['node']}` | {_kind(c)} | {len(c['local']['members'])} nodes, "
                         f"{len(c['local']['external'])} external, {len(c['local']['unresolved'])} unresolved | "
                         f"{len(g['direct'])} direct, {g['transitive_count']} transitive"
                         f"{', ' + str(c['possible_callers']['count']) + ' possible' if c['possible_callers']['count'] else ''} | "
                         f"{g['test_count']} | {label} | {conflicts or ''} |")
        lines.append("")
    for c in changes:
        lines += [f"## `{c['node']}` ({_kind(c)}, line {c['line']})", ""]
        overlaps = [o for o in report["concurrent"]["overlaps"] if o["change"] == c["node"]]
        if c["kind"] == "file":
            lines += [f"Not analysed ({c['reason']}): its nodes, what they read and what reads them are unknown.", ""]
            lines += _overlap_lines(overlaps, limit)
            continue
        if c["change"] == "not compared":
            lines += [f"The base copy of the file was not analysed ({c['reason']}), so this is the code as it is in the "
                      "worktree, not compared with the base.", ""]
        local = c["local"]
        state = ("unchanged" if local["before_hash"] == local["after_hash"] else
                 f"`{(local['before_hash'] or 'none')[:12]}` → `{(local['after_hash'] or 'none')[:12]}`")
        lines += [f"**Local scope**: slice hash {state}.", ""]
        reads = [m for m in local["members"] if m != c["node"]]
        lines += [f"- reads `{m}`" for m in _cut(reads, limit)]
        if limit is not None and len(reads) > limit:
            lines.append(f"- … {len(reads) - limit} more")
        if local["external"]:
            lines.append(f"- external (not hashed): {', '.join(f'`{e}`' for e in _cut(local['external'], limit))}"
                         + (f" and {len(local['external']) - limit} more"
                            if limit is not None and len(local["external"]) > limit else ""))
        for reason in _cut(local["unresolved"], limit):
            lines.append(f"- unresolved: {reason}")
        if limit is not None and len(local["unresolved"]) > limit:
            lines.append(f"- … {len(local['unresolved']) - limit} more unresolved")
        g = c["global"]
        lines += ["", f"**Global scope**: {len(g['direct'])} direct and {g['transitive_count']} transitive readers, "
                      f"{g['test_count']} of them tests.", ""]
        if g.get("by_depth"):
            lines += ["Readers by distance: " + ", ".join(f"{d}: {n}" for d, n in sorted(g["by_depth"].items())), ""]
        if g.get("module_level"):
            lines += ["Module-level code that names it (its other readers are not followed): "
                      + ", ".join(f"`{m}`" for m in _cut(g["module_level"], limit))
                      + (f" and {len(g['module_level']) - limit} more"
                         if limit is not None and len(g["module_level"]) > limit else ""), ""]
        for item in _cut(g["transitive"], limit):
            lines.append(f"- {'  ' * (item['depth'] - 1)}`{item['node']}` (depth {item['depth']})")
        if limit is not None and len(g["transitive"]) > limit:
            lines.append(f"- … {len(g['transitive']) - limit} more")
        still = g.get("still_named_by") or []
        lines += [f"- still names it: `{n}`" for n in _cut(still, limit)]
        if limit is not None and len(still) > limit:
            lines.append(f"- … {len(still) - limit} more still name it")
        if c["possible_callers"]["count"]:
            lines.append(f"- possible callers by method name only: {c['possible_callers']['count']} "
                         f"(e.g. {', '.join(f'`{n}`' for n in c['possible_callers']['nodes'][:3])})")
        lines += [""] + _status_lines(c["rewrite_status"])
        lines += [""] + _overlap_lines(overlaps, limit) if overlaps else [""]
    if report["records"]:
        lines += ["## tq optimize records given (--certificate)", ""]
        for check in report["records"]:
            lines += [f"### `{check['node'] or check['record']}`", "",
                      f"`{check['record']}`: {check['status']}"
                      + (f"; edited by this change" if check.get("edited_by_this_change") else ""), ""]
            lines += [f"- {reason}" for reason in check["reasons"]]
            if check.get("rewrite_status"):
                lines += [""] + _status_lines(check["rewrite_status"])
            lines.append("")
    if report["not_analysed"]:
        lines += ["## Files not analysed", "", "They are not in the graph: code they hold and the edges through them "
                  "are missing from every slice and reader list above.", ""]
        items = list(report["not_analysed"].items())
        lines += [f"- `{path}`: {reason}" for path, reason in _cut(items, limit)]
        if limit is not None and len(items) > limit:
            lines.append(f"- … {len(items) - limit} more")
        lines.append("")
    if report["unmodeled_files"]:
        lines += ["## Files outside the Python graph", "",
                  *[f"- `{p}`" for p in _cut(report["unmodeled_files"], limit)]]
        if limit is not None and len(report["unmodeled_files"]) > limit:
            lines.append(f"- … {len(report['unmodeled_files']) - limit} more")
        lines.append("")
    lines += ["## Limits", "", *[f"- {item}" for item in report["limits"]],
              f"- Concurrent changes seen: {report['concurrent']['seen']}.", ""]
    text = "\n".join(lines)
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text


def _overlap_lines(overlaps, limit):
    if not overlaps:
        return []
    lines = ["**Concurrent changes**:", ""]
    lines += [f"- {o['source']}{' (' + o['branch'] + ')' if o.get('branch') else ''} {o['relation']}: "
              f"`{o['node']}` ({o['their_change']})" for o in _cut(overlaps, limit)]
    if limit is not None and len(overlaps) > limit:
        lines.append(f"- … {len(overlaps) - limit} more")
    return lines + [""]


def _status_lines(status):
    if status["kind"] == REWRITE:
        lines = [f"**Rewrite status**: {REWRITE} ({status['rule']} rule): {status['meaning']}. "
                 + (f"Basis: {status['basis']}. " if status.get("basis") else "") + f"Record: `{status['record']}`."]
        return lines + ["Callers can still observe: " + "; ".join(status["unmodeled_channels"]) + "."]
    if status["kind"] == UNVERIFIED:
        return ([f"**Rewrite status**: {UNVERIFIED} (`{status['guard']}`, template {status['template']}): "
                 f"{status['meaning']}."] + [f"- {reason}" for reason in status["reasons"]])
    return [f"**Rewrite status**: {status['kind']}: {status['meaning']}."] + [f"- {r}" for r in status.get("reasons", [])]


def check_certificate(path: Path, worktree: Path | None):
    """Per-function freshness of a tq optimize record (certificate.json for the prefix rule, check-record.json for
    the heap rule): re-hash the slice of the function the record covers, and the files around it
    (Index.certificate_slice). "unknown" when the slice was recorded in another format, or when the hashes differ
    and the difference may come from this Python rather than the code."""
    record = json.loads(path.read_text())
    recorded = record.get("slice")
    if not recorded:
        return {"status": "unknown", "reasons": ["the record has no slice (made before tq scope)"]}
    if recorded.get("format") != SLICE_FORMAT:
        return {"status": "unknown", "node": recorded.get("node"),
                "reasons": [f"the slice was recorded in format {recorded.get('format', 'tq-slice-v1')}; this tq scope "
                            f"reads {SLICE_FORMAT}, which hashes and resolves code differently, so the two cannot be "
                            "compared. Run tq optimize again to record a new slice"]}
    if worktree is None:
        worktree = Path(record["applied"]["worktree"])
        if not worktree.is_dir():
            raise ValueError(f"The record's applied worktree {worktree} no longer exists; pass --worktree")
    root = Path(_git(worktree, "rev-parse", "--show-toplevel"))
    observed = snapshot_worktree(root, tuple(record.get("exclusions", ())))
    index = Index(root, list(observed.files))
    current = index.certificate_slice(recorded["node"], recorded.get("read_files", ()))
    old, new = recorded["members"], current["members"]
    reasons = [f"{n} changed" for n in sorted(set(old) & set(new)) if old[n] != new[n]]
    reasons += [f"{n} added to the slice" for n in sorted(set(new) - set(old))]
    reasons += [f"{n} left the slice" for n in sorted(set(old) - set(new))]
    for key in ("external", "unresolved"):
        reasons += [f"{key} name now read: {n}" for n in sorted(set(current[key]) - set(recorded[key]))]
        reasons += [f"{key} name no longer read: {n}" for n in sorted(set(recorded[key]) - set(current[key]))]
    was, now = recorded.get("context", {}), current["context"]
    reasons += [f"{key} changed" for key in sorted(set(was) & set(now)) if was[key] != now[key]]
    reasons += [f"{key} is new around the slice" for key in sorted(set(now) - set(was))]
    reasons += [f"{key} is no longer around the slice" for key in sorted(set(was) - set(now))]
    files = {m.partition("::")[0] for m in old} | {key.rpartition(" (")[0] for key in was}
    broken = {path: index.module(path) for path in sorted(files) if path.endswith(".py")}
    broken = {path: module for path, module in broken.items() if module.error}
    reasons += [f"{path} {module.error}" for path, module in broken.items()]
    status = "current" if current["hash"] == recorded["hash"] else "stale"
    made, here = recorded.get("python"), _python()
    limited = [path for path, module in broken.items() if module.error_kind == "could not be analysed"]
    unparsed = [path for path, module in broken.items() if module.error_kind == "does not parse"]
    if status == "stale" and limited:
        # The file was analysed when the record was made; a recursion or memory limit here says nothing about
        # whether its code changed.
        status = "unknown"
        reasons.append(f"{', '.join(limited)} could not be analysed with Python {here}, so whether that code changed "
                       "is not known")
    elif status == "stale" and made != here and (unparsed or not {made, here} <= set(CANONICAL_PYTHONS)):
        status = "unknown"
        reasons.append(f"the slice was recorded with Python {made} and checked with Python {here}; "
                       + (f"{', '.join(unparsed)} may use syntax that Python {here} does not parse" if unparsed else
                          f"the canonical AST form was compared only on {', '.join(CANONICAL_PYTHONS)}")
                       + ", so the difference may come from the Python version")
    return {"status": status, "node": recorded["node"], "slice_hash": current["hash"], "reasons": reasons,
            "worktree": str(root),
            "interpretation": "Freshness of the static slice of the function the record covers (a certificate for "
                              "the Lean-proved prefix rule, a check record for the heap rule, which has no Lean proof), "
                              "the import-time code of the files that hold it, and the other files the extractor read. "
                              "Only whether that code changed is checked, not the proof or the checks behind the record. "
                              "Other edits do not count; edits reached only dynamically, or through a gap "
                              "docs/SCOPE.md lists, are not seen"}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq scope", description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", default="HEAD", help="Commit to compare the worktree against (default HEAD)")
    parser.add_argument("--worktree", type=Path)
    parser.add_argument("--upstream", help="Also report new commits on this ref (e.g. origin/main) that overlap")
    parser.add_argument("--output", type=Path, default=Path("data/cache/scope/latest"))
    parser.add_argument("--limit", type=int, default=25,
                        help="Most items report.md lists per section (report.json and the analysis use all of them)")
    parser.add_argument("--certificate", type=Path, action="append", default=[],
                        help="A tq optimize record (certificate.json or check-record.json) to check against this "
                             "worktree (repeatable); without one, no function is reported as a checked rewrite")
    parser.add_argument("--check-certificate", type=Path,
                        help="Check the slice freshness of a tq optimize record (certificate.json or check-record.json)")
    args = parser.parse_args(argv)
    try:
        if args.check_certificate:
            result = check_certificate(args.check_certificate, args.worktree)
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "current" else 2
        root = Path(_git(args.worktree or Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
        output = args.output.resolve()
        exclusions = (".pytest_cache",)
        if output.is_relative_to(root):
            exclusions += (output.relative_to(root).as_posix(),)
        report = scope(root, args.base, args.upstream, exclusions, args.certificate)
        output.mkdir(parents=True, exist_ok=True)
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        (output / "report.md").write_text(markdown(report, args.limit))
        print(json.dumps({"changes": len(report["changes"]),
                          "indirectly_affected": report["indirectly_affected"]["count"],
                          "concurrent_overlaps": len(report["concurrent"]["overlaps"]),
                          "not_analysed": len(report["not_analysed"]),
                          "report": str(output / "report.md")}, indent=2))
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, RecursionError) as exc:
        print(f"tq scope: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
