"""Security track: Merkle scope -> file sinks -> exploit or Lean proof -> proved fix.

The same loop as the optimization track, with a stated safety property in place
of a reference implementation. The property here is path containment: the file
the OS opens lies under the function's base directory, in a lexical POSIX path
model (see TRUST). Every call to the builtin ``open(...)`` in the scanned files
gets one of three results:

- ``proved``: Lean checks that, under the function's own modeled guards, every
  input keeps the opened path under the base in the model (for a base
  parameter, any clean absolute base), and at least one bounded run reached
  open() and agreed with the model;
- ``vulnerable``: running the extracted function finds an input for which it
  calls open() with a path outside the base; Lean also checks the escape on
  the model;
- ``unknown``: anything else, including every open() outside a top-level
  function, a function outside the modeled subset, a module or function that
  binds open, os or posixpath other than by the standard imports, or a module
  outside the subset of Python a proof needs (untrusted_binding), model and
  execution disagreeing, and no bounded run reaching open().

For a vulnerable sink, a guarded fix is synthesized, re-analyzed, and must
itself receive a proof before it is offered (or applied with ``--apply``). That
proof covers containment in the model; it says nothing about the function's
other behavior.

Safety. Repository modules are parsed, never imported. A function runs only
after ``check_function`` has accepted its whole body: every statement and
expression must be one of the constructs the reader models (see its
docstring); anything else makes the function unknown, and it is not run.
compile_function repeats the check on the exact tree it compiles and removes
annotations, so they never run. Accepted functions run in this process, once
per distinct bounded input (1,405 runs), with a stub ``os`` (posixpath; realpath and abspath as
normpath) and an ``open`` that records the path and raises. This is not an OS
sandbox: run the scan only on code you would run yourself.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
import copy
from dataclasses import dataclass, field
import difflib
import itertools
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import traceback
from types import ModuleType, SimpleNamespace

from . import certify as backend
from .merkle import compare, python_impact, snapshot_commit, snapshot_worktree
from .python_subset import SourceView, Unsupported

LIBRARY = backend.LEAN_DIR.joinpath("PathSafety.lean.inc").read_text(encoding="utf-8")
DEFAULT_BASE = "/srv/data"
OUTPUT_DIR = "data/cache/security-check/"   # the tool's own output; the snapshot leaves out only this (and --output)

TRUST = [
    "The Python AST reader and the correspondence between os.path.join/normpath/realpath, str.startswith and the Lean "
    "segment model are trusted, not proved; a differential run compares them on every bounded input whose run "
    "reaches open()",
    "Paths are POSIX paths: the model and the bounded runs use posixpath. Windows paths (ntpath: drive letters, "
    "backslash separators) are outside the model",
    "The names open, os and posixpath are taken to be the builtin open() and the standard os and posixpath modules "
    "(so os.path.join and the other modeled functions are the standard ones). Checked, or the function is unknown: "
    "(1) neither the module scope nor the function binds open, os, posixpath or __builtins__ except by import os, "
    "import os.path or import posixpath (not by any other import or alias, an assignment, def, class, parameter, "
    "for, with, except or match target, :=, del or type statement), there is no global declaration of one of these "
    "names anywhere in the module, and no star import, which may bind any name; (2) nothing in the module assigns to "
    "or deletes an attribute through the names os, posixpath, builtins or __builtins__ (os.path.join = ...), or an "
    "item through builtins or __builtins__ (__builtins__['open'] = ...); (3) every scope of the module stays in this "
    "subset of Python. It does not use exec, eval, compile, setattr, delattr, globals, locals, vars or __import__ "
    "where the name may be the builtin (any use but of a local variable of the function it is in, or of an enclosing "
    "function). It does not import builtins or importlib, and does not mention __builtins__, sys.modules (the "
    "attribute modules of sys under any name, or of any name or attribute called sys; from sys import modules), an "
    "attribute named __builtins__, __globals__, __self__, f_globals, f_locals or f_builtins (also as a literal "
    "getattr or hasattr name), or a string equal to one of those six names. It uses os, os.path, posixpath and sys, "
    "under any name its imports give them (import os.path as p, from os import path) and as modules that are "
    "attributes of them (os.path, os.sys), only as the object of an attribute whose name does not start with __ "
    "(sys.__stdin__, sys.__stdout__ and sys.__stderr__ aside): os.path.join, sys.stdout = ..., or getattr(os, "
    "'name') and hasattr(os, 'name') with a literal name; not as a value (p = os.path, f(os)). A class attribute is "
    "not such a name, so it does not import os, os.path, posixpath or sys, in any form (import os, import os.path as "
    "p, from os import path), in a class body (class Paths: import os.path as p binds Paths.p). It assigns to or "
    "deletes nothing through os, os.path or posixpath except items of os.environ and os.environb. It assigns to or "
    "deletes an attribute only through a name, or attributes and items of a name, not of a value computed there "
    "(getattr(os, 'path').join = ...). It assigns to or deletes no attribute named open, os, posixpath, __code__, "
    "__defaults__ or __kwdefaults__, and no item with the literal key 'open', 'os', 'posixpath' or '__builtins__', "
    "of any object. It does not use the special methods __setattr__, __delattr__, __set__ and __delete__, which set "
    "or delete an attribute as setattr and delattr do: no attribute with one of those names, of any object "
    "(object.__setattr__(f, '__code__', c), super().__setattr__(name, value)), also as a literal getattr or hasattr "
    "name, and no string equal to one of them (operator.methodcaller('__setattr__', ...)); and it calls __setitem__ "
    "or __delitem__ with none of those four literal keys (d.__setitem__('open', f), dict.__setitem__(d, 'open', f)). "
    "It does not install a trace or profile function, which runs at every call or line and can change what a "
    "function does (a trace function can set f_lineno and skip a guard): no attribute named settrace, setprofile, "
    "settrace_all_threads, setprofile_all_threads, _settraceallthreads, _setprofileallthreads, _trace_hook, "
    "_profile_hook or monitoring, of any object (sys.settrace, threading.settrace, sys.monitoring), also as a literal "
    "getattr or hasattr name; no string equal to one of those names but monitoring; and no import of one of them from "
    "sys or threading (from sys import settrace). "
    "Assumed, not checked: that those imports load the standard library modules; other modules: that no other "
    "module changes these names or objects or runs code for this one (a string it evaluates), and that no other "
    "module, and no library or builtin function this module calls (pdb.set_trace(), the set_trace() of a bdb.Bdb "
    "subclass, breakpoint() after sys.breakpointhook is set), installs a trace or profile function; values from other modules or calls: that nothing changes these names or objects through a value this "
    "module gets from another module or from a call (shutil.os.path.join = ..., "
    "inspect.getmodule(len).__dict__.update(open=f), operator.setitem(inspect.getmodule(len).__dict__, 'open', f)), "
    "or through a bound method held under another name (put = inspect.getmodule(len).__dict__.__setitem__, then "
    "put('open', f)), or through a library function that sets an attribute or an item it is given by name "
    "(functools.update_wrapper(os.path.join, f, assigned=('__code__',)), functools.wraps, "
    "unittest.mock.patch('os.path.join', f), patch.object, patch.dict); this module imported under another name (import app.files as me, then "
    "me.__dict__.update(open=f)); attribute names computed at run time (getattr(f, name), getattr(threading, 'set' + "
    "'trace')), and strings other than the refused names that a library function looks up "
    "(operator.attrgetter('x.__globals__')); code objects built at run time (marshal, the function type); ctypes, gc "
    "and similar tools that reach into the interpreter",
    "The opened file is the lexical normalization of the path passed to open, and realpath is modeled as normpath: "
    "symlinks, hard links, mounts, case-insensitive file systems and time-of-check/time-of-use races are outside "
    "the model",
    "A base parameter is assumed to be a clean absolute path (no empty, '.' or '..' segments). A constant base must "
    "be a module-level string literal bound nowhere else in the module, in a module without a star import "
    "(from x import *, which may bind any name), and is checked to be clean; the module's own dynamic ways to "
    "rebind it (globals(), setattr, exec) are outside the subset above, but rebinding it from another module, or "
    "through this module imported under another name, is not detected",
    "Only path containment at the builtin open() is covered: other sinks, other vulnerability classes, and "
    "whole-application security are not assessed",
    "Counterexamples come from executing the extracted function on bounded inputs; absence of one is not a proof"]

JOIN_CALLS = {("os", "path", "join"), ("posixpath", "join")}
NORM_CALLS = {("os", "path", name) for name in ("normpath", "realpath", "abspath")} | {
    ("posixpath", name) for name in ("normpath", "realpath", "abspath")}
ABS_CALLS = {("os", "path", "isabs"), ("posixpath", "isabs")}


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return tuple([node.id, *reversed(parts)])
    return None


def is_open_call(node):
    """A call through the name `open`, the only sink this track covers. extract refuses a function whose module or
    own scope binds that name (untrusted_binding), so in a modeled function it is the builtin open()."""
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open"


# ------------------------------------------------- the names a proof trusts

# What a proof takes these names to be. The builtins a function sees come from its module's __builtins__,
# so binding that name changes what open is.
TRUSTED_NAMES = {"open": "the builtin open()", "os": "the standard os module",
                 "posixpath": "the standard posixpath module", "__builtins__": "the builtins"}
# Assigning to or deleting an attribute through these names changes the objects a proof relies on (os.path.join = ...).
TRUSTED_OBJECTS = {"os": "the standard os module", "posixpath": "the standard posixpath module",
                   "builtins": "the builtins module", "__builtins__": "the builtins"}
BUILTINS_NAMES = ("builtins", "__builtins__")   # assigning to or deleting an item through these changes a builtin
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
TARGETS = {ast.Assign: "an assignment to {}", ast.AugAssign: "an assignment to {}", ast.AnnAssign: "an assignment to {}",
           ast.For: "the for target {}", ast.AsyncFor: "the for target {}", ast.With: "the with target {}",
           ast.AsyncWith: "the with target {}", ast.NamedExpr: "{} := ...", ast.Delete: "del {}"}
if hasattr(ast, "TypeAlias"):
    TARGETS[ast.TypeAlias] = "type {}"


def standard_import(node, alias):
    """`import os`, `import os.path` or `import posixpath`: the only bindings of a trusted name a proof accepts."""
    return isinstance(node, ast.Import) and ((alias.name in ("os", "posixpath") and alias.asname in (None, alias.name))
                                             or (alias.name == "os.path" and alias.asname is None))


def scope_bindings(body):
    """Yield (name, binding, line, standard) for each name that the code in `body` binds in its own scope.

    Nested functions, lambdas, classes and comprehensions have scopes of their own, so their bodies are not
    entered. The parts of them that run in this scope are: a definition's decorators, default values,
    annotations, base classes and keywords, and a walrus (:=) in a comprehension, which binds the enclosing
    scope. A star import is yielded with the name "*". Iterative: deep nesting costs no recursion.
    """
    stack = [(node, None) for node in reversed(body)]
    while stack:
        node, owner = stack.pop()
        if isinstance(node, (ast.stmt, ast.NamedExpr)):
            owner = node
        children = list(ast.iter_child_nodes(node))
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if isinstance(node, ast.Import):
                    text, name = f"import {alias.name}", alias.asname or alias.name.split(".")[0]
                else:
                    text, name = f"from {'.' * node.level}{node.module or ''} import {alias.name}", alias.asname or alias.name
                yield name, text + (f" as {alias.asname}" if alias.asname else ""), node.lineno, standard_import(node, alias)
        elif isinstance(node, DEFINITIONS):
            keyword = {ast.FunctionDef: "def", ast.AsyncFunctionDef: "async def", ast.ClassDef: "class"}[type(node)]
            yield node.name, f"{keyword} {node.name}", node.lineno, False
            children = [child for child in children if all(child is not s for s in node.body)]
        elif isinstance(node, ast.Lambda):
            children = [node.args]
        elif isinstance(node, COMPREHENSIONS):
            for inner in ast.walk(node):
                if isinstance(inner, ast.NamedExpr):
                    yield inner.target.id, f"{inner.target.id} := ...", inner.lineno, False
            children = []
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            yield node.id, TARGETS.get(type(owner), "a binding of {}").format(node.id), node.lineno, False
        elif isinstance(node, ast.ExceptHandler) and node.name:
            yield node.name, f"except ... as {node.name}", node.lineno, False
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            yield node.name, f"the match capture {node.name}", node.lineno, False
        elif isinstance(node, ast.MatchMapping) and node.rest:
            yield node.rest, f"the match capture **{node.rest}", node.lineno, False
        stack.extend((child, owner) for child in reversed(children))


def untrusted_binding(tree, function):
    """Why open, os or posixpath in `function` may not be what a proof takes them to be, or None.

    A proof takes open to be the builtin open(), and os and posixpath (so also os.path.join and the other
    functions the reader models) to be the standard modules. Refused, with the binding and its line: a
    binding of open, os, posixpath or __builtins__ in the module scope or in the function (a parameter
    included) by anything but `import os`, `import os.path` or `import posixpath`; a star import, which may
    bind any name; a `global` declaration of one of these names anywhere in the module; an assignment
    to, or deletion of, an attribute through the names os, posixpath, builtins or __builtins__, or an item
    through builtins or __builtins__, anywhere in the module; and, when none of these is found, the first
    place where the module leaves the subset of Python a proof needs (outside_subset). Not detected (TRUST
    lists what stays assumed): changes made from another module, or a trace function another module or a
    library function installs (pdb.set_trace()), through a value from another module or a call, through this
    module imported under another name, through an attribute name computed at run time, with code objects
    built at run time, or through ctypes, gc and the like.
    """
    arguments = function.args
    parameters = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs,
                  *(a for a in (arguments.vararg, arguments.kwarg) if a is not None)]
    found = []
    for name, binding, line, standard in [*scope_bindings(tree.body), *scope_bindings(function.body),
                                          *((a.arg, f"the parameter {a.arg}", function.lineno, False) for a in parameters)]:
        if name == "*":
            found.append((line, f"{binding} on line {line} may bind any name, including open, which a proof takes "
                                f"to be {TRUSTED_NAMES['open']}"))
        elif name in TRUSTED_NAMES and not standard:
            verb = "deletes" if binding.startswith("del ") else "binds"
            found.append((line, f"{binding} on line {line} {verb} {name}, which a proof takes to be {TRUSTED_NAMES[name]}"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Global):
            found += [(node.lineno, f"global {name} on line {node.lineno} lets a function or class bind {name}, which "
                                    f"a proof takes to be {TRUSTED_NAMES[name]}") for name in node.names if name in TRUSTED_NAMES]
        elif isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.ctx, (ast.Store, ast.Del)):
            # An item of __builtins__ (a dict outside __main__) or builtins.__dict__ is a builtin; an item through
            # os (os.environ[...] = ...) is not an attribute of a module, so only the builtins are checked here.
            chain = dotted(node) if isinstance(node, ast.Attribute) else dotted(node.value)
            if chain and chain[0] in (TRUSTED_OBJECTS if isinstance(node, ast.Attribute) else BUILTINS_NAMES):
                change = "del" if isinstance(node.ctx, ast.Del) else "an assignment to"
                found.append((node.lineno, f"{change} {ast.unparse(node)} on line {node.lineno} changes {chain[0]}, "
                                           f"which a proof takes to be {TRUSTED_OBJECTS[chain[0]]}"))
    if found:
        return min(found)[1]
    outside = outside_subset(tree)
    return min(outside)[2] if outside else None


# ------------------------------------------------- the subset of Python a provable module stays in

# Each construct below is a way, written in the module itself, to change at run time what open, os, os.path or
# posixpath are, or the code of a function. A proof needs a module with none of them, in any scope (outside_subset).
DYNAMIC = ("exec", "eval", "compile", "setattr", "delattr", "globals", "locals", "vars", "__import__")
NAMESPACES = {"__builtins__": "the builtins", "__globals__": "the names of a function's module",
              "__self__": "the module a builtin function belongs to (len.__self__ is the builtins module)",
              "f_globals": "the names of a running frame's module", "f_builtins": "the builtins of a running frame",
              "f_locals": "the names of a running frame (at module level, the module's names)"}
UNIMPORTED = ("builtins", "importlib")
READ_ONLY = {"os": os, "os.path": posixpath, "posixpath": posixpath, "sys": sys}
# Never imported in a class body, in any form: the class attribute such an import binds (Paths.p after
# `class Paths: import os.path as p`) is not a name the module tracking in outside_subset follows.
CLASS_IMPORTS = ("os", "posixpath", "sys", *UNIMPORTED)
STREAMS = ("__stdin__", "__stdout__", "__stderr__")     # the only attributes starting with __ read through sys
BOUND = ("open", "os", "posixpath")                     # setting an attribute or item of these names may bind them
ITEM_KEYS = BOUND + ("__builtins__",)                   # no item with one of these literal keys is set or deleted
CODE = ("__code__", "__defaults__", "__kwdefaults__")   # setting these changes what a function does
# Special methods that set or delete an attribute, as setattr and delattr do: refused as an attribute of any object
# (object.__setattr__, super().__setattr__), as a literal getattr or hasattr name, and as a string (methodcaller).
SETTERS = ("__setattr__", "__delattr__", "__set__", "__delete__")
SETTING = "which sets or deletes an attribute as setattr and delattr do"
ITEM_SETTERS = ("__setitem__", "__delitem__")           # called with a literal key in ITEM_KEYS: like an item store
# Names in sys and threading that install a trace or profile function (assigned, for threading's _trace_hook and
# _profile_hook): refused as an attribute of any object, as a literal getattr or hasattr name, as a string, and
# imported from sys or threading. sys.monitoring, which registers such functions too, is refused the same way, except
# as a string. A trace function runs at every line and can set f_lineno, which skips a guard.
TRACERS = ("settrace", "setprofile", "settrace_all_threads", "setprofile_all_threads", "_settraceallthreads",
           "_setprofileallthreads", "_trace_hook", "_profile_hook")
TRACING = ("which can install a function that runs at every call or line, where it can change what a function does "
           "(a trace function can set f_lineno and skip a guard)")
_SUBSET = {}                                            # the last tree outside_subset looked at, and its result


class Scope:
    """A module, class body, or function (a lambda and a comprehension are functions here), with its bindings."""

    def __init__(self, kind, parent=None, node=None):
        self.kind, self.parent, self.node = kind, parent, node
        self.bound = set()          # names bound in this scope
        self.modules = {}           # name -> module, for a name bound here by an import of one of READ_ONLY
        self.declared = {}          # name -> "global" or "nonlocal"


def import_target(node, alias):
    """The READ_ONLY module (or a module that is an attribute of one, as os.path is of os) that `alias` binds."""
    if isinstance(node, ast.Import):
        return READ_ONLY.get(alias.name if alias.asname else alias.name.split(".")[0])
    if node.level or node.module not in READ_ONLY:
        return None
    value = getattr(READ_ONLY[node.module], alias.name, None)
    return value if isinstance(value, ModuleType) else None


def scopes(tree, parent):
    """Map id(node) -> the Scope that node's code runs in, with each scope's bindings. Iterative.

    Decorators, default values, annotations, base classes and class keywords run in the enclosing scope, and so
    does the first iterable of a comprehension; a := in a comprehension binds the enclosing function or module.
    """
    top = Scope("module")
    where, bindings = {}, []
    stack = [(tree, top)]
    while stack:
        node, scope = stack.pop()
        where[id(node)] = scope
        inner, inside = None, ()
        if isinstance(node, (*DEFINITIONS, ast.Lambda)):
            inner = Scope("class" if isinstance(node, ast.ClassDef) else "function", scope, node)
            inside = node.body if isinstance(node.body, list) else [node.body]
            inside = [*inside, *getattr(node, "type_params", [])]
            if not isinstance(node, ast.Lambda):
                bindings.append((scope, node.name, None))
            if not isinstance(node, ast.ClassDef):
                arguments = node.args
                bindings += [(inner, a.arg, None) for a in [*arguments.posonlyargs, *arguments.args,
                                                             *arguments.kwonlyargs, arguments.vararg, arguments.kwarg] if a]
            bindings += [(inner, p.name, None) for p in getattr(node, "type_params", [])]
        elif isinstance(node, COMPREHENSIONS):
            inner = Scope("comprehension", scope)
            inside = [child for child in ast.iter_child_nodes(node)]
        elif isinstance(node, ast.comprehension) and parent[id(node)].generators[0] is node:
            stack.append((node.iter, scope.parent))       # the first iterable runs in the enclosing scope
            stack += [(child, scope) for child in ast.iter_child_nodes(node) if child is not node.iter]
            continue
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            target = scope
            while isinstance(parent.get(id(node)), ast.NamedExpr) and target.kind == "comprehension":
                target = target.parent
            bindings.append((target, node.id, None))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            bindings += [(scope, alias.asname or alias.name.split(".")[0], import_target(node, alias))
                         for alias in node.names if alias.name != "*"]
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            kind = "global" if isinstance(node, ast.Global) else "nonlocal"
            scope.declared.update((name, kind) for name in node.names)
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
            bindings.append((scope, node.name, None))
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bindings.append((scope, node.rest, None))
        ids = {id(child) for child in inside}
        stack += [(child, inner if id(child) in ids else scope) for child in ast.iter_child_nodes(node)]
    # A global declaration binds the name in the module, a nonlocal one in the nearest enclosing function that binds
    # it; those are placed once every other binding is.
    nonlocal_ = [b for b in bindings if b[0].declared.get(b[1]) == "nonlocal"]
    for scope, name, module in [b for b in bindings if b[0].declared.get(b[1]) != "nonlocal"] + nonlocal_:
        if scope.declared.get(name) == "global":
            scope = top
        elif scope.declared.get(name) == "nonlocal":
            scope = scope.parent
            while scope.parent and (scope.kind == "class" or name not in scope.bound):
                scope = scope.parent
        scope.bound.add(name)
        if module is not None:
            scope.modules[name] = module
    return where


def reads(scope, name):
    """The scopes a reference to `name` in `scope` may read, innermost first; None stands for the builtins.

    A name a function binds is its own. Otherwise the lookup goes to the enclosing functions (class bodies are
    skipped), then the module and the builtins: a module-level name may not be bound yet when the reference runs. A
    class body that binds the name reads its own namespace, then the module and the builtins, skipping functions.
    """
    top = scope
    while top.parent:
        top = top.parent
    outer = ([top] if name in top.bound else []) + [None]
    if scope.kind == "class" and name not in scope.declared and name in scope.bound:
        return [scope, *outer]
    here = scope
    while here.kind != "module":
        kind = here.declared.get(name)
        if kind == "global":
            break
        if kind is None and name in here.bound and here.kind != "class":
            return [here]
        here = here.parent
    return outer


def attribute(node, builtin):
    """(object, name) when `node` reads an attribute: x.name, or getattr(x, 'name') or hasattr(x, 'name') with a
    constant name and the builtin getattr or hasattr. Else None."""
    if isinstance(node, ast.Attribute):
        return node.value, node.attr
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("getattr", "hasattr")
            and builtin(node.func) and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant)
            and isinstance(node.args[1].value, str)):
        return node.args[0], node.args[1].value
    return None


def outside_subset(tree):
    """(line, construct, reason) for each place where the module leaves the subset of Python a proof needs.

    The subset, in every scope of the module (see TRUST): no exec, eval, compile, setattr, delattr, globals, locals,
    vars or __import__ that may be the builtin (that is, not a local variable of the function it is in or of an
    enclosing function); no reference to __builtins__, and no attribute named __builtins__, __globals__, __self__,
    f_globals, f_locals or f_builtins (nor a string constant equal to one of them); no sys.modules; no import of
    builtins or importlib. os, os.path, posixpath and sys, under any name an import gives them (import os.path as p,
    from os import path) and as modules that are attributes of them (os.path, os.sys), are used only as the object
    of an attribute (os.path.join, sys.stdout = ..., getattr(os, 'name'), hasattr(os, 'name')) whose name does not
    start with __ (sys.__stdout__, __stdin__ and __stderr__ aside); a class attribute is not such a name, so none of
    them is imported in a class body, in any form (CLASS_IMPORTS); nothing is assigned to or deleted through os,
    os.path or posixpath, except an item of os.environ or os.environb. An attribute is assigned or deleted only
    through a name, or attributes and items of a name (not getattr(os, 'path').join = ...). No attribute named open,
    os, posixpath, __code__, __defaults__ or __kwdefaults__, and no item with the literal key open, os, posixpath or
    __builtins__, is assigned or deleted through any object. The special methods in SETTERS are not used: no
    attribute with one of their names, of any object (also as a literal getattr or hasattr name), and no string equal
    to one; __setitem__ and __delitem__ are not called with one of the literal keys above. No attribute named one of
    TRACERS or monitoring, of any object (also as a literal getattr or hasattr name), no string equal to one of
    TRACERS, and no import of one of those names from sys or threading. TRUST states the same rule.
    """
    cached = _SUBSET.get(id(tree))
    if cached and cached[0] is tree:
        return cached[1]
    parent = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    where = scopes(tree, parent)
    found = []

    def builtin(name):          # whether this name may be the builtin of that name
        return None in reads(where[id(name)], name.id)

    def only_builtin(name):     # whether it can only be the builtin
        return reads(where[id(name)], name.id) == [None]

    # Expressions that are one of READ_ONLY (or a module that is an attribute of one), and how each is used.
    modules, work = {}, []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            module = next((s.modules[node.id] for s in reads(where[id(node)], node.id) if s and node.id in s.modules),
                          None)
            if module is not None:
                modules[id(node)] = module
                work.append(node)
    while work:
        node = work.pop()
        module, user = modules[id(node)], parent.get(id(node))
        read = attribute(user, only_builtin)
        if read is None or read[0] is not node:
            found.append((node.lineno, "a module used as a value",
                          f"{ast.unparse(node)} on line {node.lineno} is the module {module.__name__}, used other than "
                          "as the object of an attribute, so code could change it under another name"))
            continue
        name = read[1]
        if module is sys and name == "modules":
            found.append((user.lineno, "sys.modules", f"{ast.unparse(user)} on line {user.lineno} is sys.modules, "
                                                      "through which code could change any module"))
            continue
        if name.startswith("__") and not (module is sys and name in STREAMS):
            found.append((user.lineno, "a special attribute of a module",
                          f"{ast.unparse(user)} on line {user.lineno} uses the special attribute {name} of the module "
                          f"{module.__name__}; such attributes (__dict__, __setattr__) let code change the module"))
            continue
        if isinstance(user, ast.Attribute) and not isinstance(user.ctx, ast.Load):
            continue        # assigned to or deleted: checked below
        value = getattr(module, name, None)
        if isinstance(value, ModuleType) and not (isinstance(user, ast.Call) and user.func.id == "hasattr"):
            modules[id(user)] = value
            work.append(user)

    for node in ast.walk(tree):
        line = getattr(node, "lineno", None)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                names = [] if node.level else [node.module or ""]
            for name in names:
                if name.split(".")[0] in UNIMPORTED:
                    found.append((line, f"import {name.split('.')[0]}",
                                  f"{ast.unparse(node)} on line {line} imports {name.split('.')[0]}, which can reach "
                                  f"open, os or posixpath under another name"))
            if isinstance(node, ast.ImportFrom) and node.module == "sys" and not node.level and any(
                    a.name == "modules" for a in node.names):
                found.append((line, "sys.modules", f"{ast.unparse(node)} on line {line} imports sys.modules, through "
                                                   "which code could change any module"))
            if isinstance(node, ast.ImportFrom) and node.module in ("sys", "threading") and not node.level:
                found += [(line, f"{node.module}.{a.name}", f"{ast.unparse(node)} on line {line} imports "
                                                            f"{node.module}.{a.name}, {TRACING}")
                          for a in node.names if a.name in (*TRACERS, "monitoring")][:1]
            if where[id(node)].kind == "class":
                if isinstance(node, ast.Import):
                    hits = [(alias.name, alias.asname or alias.name.split(".")[0]) for alias in node.names
                            if alias.name.split(".")[0] in CLASS_IMPORTS]
                else:
                    hits = [] if node.level or (node.module or "").split(".")[0] not in CLASS_IMPORTS else [
                        (f"{alias.name} from {node.module}", alias.asname or alias.name) for alias in node.names]
                owner = where[id(node)].node.name
                found += [(line, "an import in a class body",
                           f"{ast.unparse(node)} on line {line} imports {source} in the body of class {owner}, as the "
                           f"class attribute {owner}.{bound}, a name this check does not follow") for source, bound in hits[:1]]
        elif isinstance(node, ast.Name) and (node.id == "__builtins__" or (
                node.id in DYNAMIC and isinstance(node.ctx, ast.Load) and builtin(node))):
            found.append((line, node.id, f"{node.id} on line {line} may be the builtin {node.id}, which can change "
                                         "what open, os and posixpath are at run time" if node.id != "__builtins__" else
                          f"__builtins__ on line {line} is the builtins of this module, which hold open"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in NAMESPACES:
            found.append((line, node.value, f"the string {node.value!r} on line {line} names {node.value}, "
                                            f"{NAMESPACES[node.value]}, which code can reach through it"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in SETTERS:
            found.append((line, node.value, f"the string {node.value!r} on line {line} names the special method "
                                            f"{node.value}, {SETTING}, which code can call through it"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in TRACERS:
            found.append((line, node.value, f"the string {node.value!r} on line {line} names {node.value}, "
                                            f"{TRACING}, which code can reach through it"))
        read = attribute(node, builtin)
        if read and read[1] in NAMESPACES:
            found.append((line, read[1], f"{ast.unparse(node)} on line {line} reaches {NAMESPACES[read[1]]}"))
        elif read and read[1] == "modules" and ((isinstance(read[0], ast.Name) and read[0].id == "sys")
                                               or (attribute(read[0], only_builtin) or (None, ""))[1] == "sys"):
            found.append((line, "sys.modules", f"{ast.unparse(node)} on line {line} is sys.modules, through which "
                                               "code could change any module"))
        elif read and read[1] in SETTERS:
            found.append((line, read[1], f"{ast.unparse(node)} on line {line} reaches the special method {read[1]}, "
                                         f"{SETTING}"))
        elif read and read[1] in (*TRACERS, "monitoring"):
            found.append((line, read[1], f"{ast.unparse(node)} on line {line} reaches {read[1]}, {TRACING}"))
        method = attribute(node.func, builtin) if isinstance(node, ast.Call) else None
        key = next((a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)
                    and a.value in ITEM_KEYS), None) if method and method[1] in ITEM_SETTERS else None
        if key is not None:
            found.append((line, f"setting [{key!r}]", f"{ast.unparse(node)} on line {line} calls {method[1]} with the "
                                                      f"key {key!r}, which sets or deletes an item named {key}, and "
                                                      f"binds {key} if the mapping holds a module's names"))
        if not isinstance(node, (ast.Attribute, ast.Subscript)) or isinstance(node.ctx, ast.Load):
            continue
        change = "del" if isinstance(node.ctx, ast.Del) else "an assignment to"
        if isinstance(node, ast.Attribute) and node.attr in BOUND + CODE:
            found.append((line, f"setting .{node.attr}", f"{change} {ast.unparse(node)} on line {line} sets an "
                          f"attribute named {node.attr}" + (", which changes what a function does" if node.attr in CODE
                                                            else f", which binds {node.attr} if the object is a module")))
        if (isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant)
                and node.slice.value in ITEM_KEYS):
            found.append((line, f"setting [{node.slice.value!r}]", f"{change} {ast.unparse(node)} on line {line} sets "
                          f"an item named {node.slice.value}, which binds {node.slice.value} if the mapping holds a "
                          "module's names"))
        environ = (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute)
                   and node.value.attr in ("environ", "environb") and modules.get(id(node.value.value)) is os)
        chain = [node.value]
        while isinstance(chain[-1], (ast.Attribute, ast.Subscript)):
            chain.append(chain[-1].value)
        through = next((n for n in reversed(chain) if modules.get(id(n)) in (os, posixpath)), None)
        if through is not None and not environ:
            found.append((line, "changing os or posixpath",
                          f"{change} {ast.unparse(node)} on line {line} goes through {ast.unparse(through)}, which a "
                          f"proof takes to be the standard {modules[id(through)].__name__} module"))
        elif isinstance(node, ast.Attribute) and not isinstance(chain[-1], ast.Name):
            found.append((line, "an attribute set through a computed value",
                          f"{change} {ast.unparse(node)} on line {line} changes an attribute of a value computed on "
                          "that line, which may be os, posixpath or the builtins"))
    _SUBSET.clear()
    _SUBSET[id(tree)] = (tree, found)
    return found


# ----------------------------------------------------------------- extraction

@dataclass
class Sink:
    index: int
    line: int
    value: str                       # "raw" | "norm": the path value passed to open
    join: str                        # "posix" (os.path.join) | "concat" (string concatenation)
    guards: list[tuple[str, str | None]]  # (kind, value) with value "raw"/"norm" for prefix checks
    dropped_guards: list[str]
    statement: int                   # index of the top-level body statement holding the sink
    expression: str


@dataclass
class Model:
    path: str
    name: str
    line: int
    arguments: list[str]
    base_param: str | None
    base_const: str | None
    user_param: str
    sinks: list[Sink]
    source: str
    constants: dict[str, str]
    node: ast.FunctionDef = field(repr=False)


class Reader:
    """Lower one function into path values, guards and open() sinks."""

    def __init__(self, node, constants, star=None):
        self.node, self.constants = node, constants
        self.star = star        # the module's `from x import *`, if any: then it has no constants
        self.arguments = [a.arg for a in node.args.posonlyargs + node.args.args]
        self.env = {}           # local name -> ("base",) | ("user",) | ("path", "raw"/"norm")
        self.base = None        # ("param", name) | ("const", value)
        self.user = None
        self.guards, self.dropped, self.sinks = [], [], []
        self.sink_calls = []    # the open() call nodes recorded as sinks
        self.join_mode = None

    def fail(self, message, node=None):
        line = getattr(node, "lineno", self.node.lineno)
        raise Unsupported(f"{message} (line {line})")

    def string(self, node):
        """Classify a string-valued expression: base, user, or a path value."""
        if isinstance(node, ast.Name):
            if node.id in self.env:
                return self.env[node.id]
            if node.id in self.constants:
                return self.bind_base(("const", self.constants[node.id]), node)
            if node.id in self.arguments:
                return ("param", node.id)
            if self.star is not None:
                self.fail(f"Unknown name {node.id}: {ast.unparse(self.star)} on line {self.star.lineno} may rebind "
                          "any module name, so no module name is used as a constant", node)
            self.fail(f"Unknown name {node.id}: not an argument, a local, or a module-level string constant "
                      "bound once", node)
        call = dotted(node.func) if isinstance(node, ast.Call) else None
        if call in JOIN_CALLS and len(node.args) == 2 and not node.keywords:
            return self.join(node.args[0], node.args[1], node, "posix")
        if call in NORM_CALLS and len(node.args) == 1 and not node.keywords:
            inner = self.string(node.args[0])
            if inner[0] == "path":
                return ("path", "norm")
            # A clean base is already normal, so in the lexical model normpath/realpath/abspath of the
            # base is the base. What realpath does with symlinks is outside the model (TRUST).
            if inner == ("base",) or (inner[0] == "param" and self.base == ("param", inner[1])):
                return ("base",)
            self.fail("Normalization of a non-path value", node)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            # base + "/" + user, or base + os.sep + user
            left = node.left
            if (isinstance(left, ast.BinOp) and isinstance(left.op, ast.Add) and self.is_sep(left.right)):
                return self.join(left.left, node.right, node, "concat")
        if isinstance(node, ast.JoinedStr) and len(node.values) == 3:
            first, sep, last = node.values
            if (isinstance(first, ast.FormattedValue) and isinstance(last, ast.FormattedValue)
                    and isinstance(sep, ast.Constant) and sep.value == "/"
                    and first.conversion == last.conversion == -1 and not first.format_spec and not last.format_spec):
                return self.join(first.value, last.value, node, "concat")
        self.fail(f"Unsupported string expression {ast.unparse(node)}", node)

    def is_sep(self, node):
        return (isinstance(node, ast.Constant) and node.value == "/") or dotted(node) in {("os", "sep"), ("posixpath", "sep")}

    def bind_base(self, base, node):
        if self.base is not None and self.base != base:
            self.fail("More than one base directory", node)
        self.base = base
        return ("base",)

    def bind_user(self, name, node):
        if self.user is not None and self.user != name:
            self.fail("More than one untrusted path argument", node)
        self.user = name
        return ("user",)

    def join(self, base_node, user_node, node, mode):
        base = self.string(base_node)
        if base[0] == "param":
            base = self.bind_base(("param", base[1]), base_node)
        if base != ("base",):
            self.fail("Join base must be a parameter or string constant", node)
        user = self.string(user_node)
        if user[0] == "param":
            user = self.bind_user(user[1], user_node)
        if user != ("user",):
            self.fail("Join argument must be the untrusted parameter", node)
        if self.join_mode not in {None, mode}:
            self.fail("Mixed os.path.join and string concatenation", node)
        self.join_mode = mode
        return ("path", "raw")

    def user_expr(self, node):
        value = self.string(node)
        if value[0] == "param":
            value = self.bind_user(value[1], node)
        return value == ("user",)

    def base_plus_sep(self, node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and self.is_sep(node.right):
            return self.string(node.left) in {("base",)} or self._param_base(node.left)
        if (isinstance(node, ast.Call) and dotted(node.func) in JOIN_CALLS and len(node.args) == 2
                and isinstance(node.args[1], ast.Constant) and node.args[1].value == ""):
            return self.string(node.args[0]) == ("base",) or self._param_base(node.args[0])
        return False

    def _param_base(self, node):
        value = self.string(node)
        if value[0] == "param":
            self.bind_base(("param", value[1]), node)
            return True
        return value == ("base",)

    def rejection(self, test):
        """Return the guards that hold when `if test: raise` does not raise, or None if none is modeled.

        In `if a or b: raise`, a disjunct the reader cannot model is dropped and recorded as an
        unmodeled guard; the modeled disjuncts are kept. The code then rejects at least every input
        the model rejects, so proofs over the model stay sound.
        """
        if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
            out, unmodeled = [], []
            for value in test.values:
                guards = self.rejection(value)
                if guards is None:
                    unmodeled.append(ast.unparse(value))
                else:
                    out += guards
            if not out:
                return None
            self.dropped += unmodeled
            return out
        # ".." in user
        if (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.In)
                and isinstance(test.left, ast.Constant) and test.left.value == ".." and self.user_expr(test.comparators[0])):
            return [("noDotDot", None)]
        # user.startswith("/") or os.path.isabs(user)
        if (isinstance(test, ast.Call) and isinstance(test.func, ast.Attribute) and test.func.attr == "startswith"
                and len(test.args) == 1 and isinstance(test.args[0], ast.Constant) and test.args[0].value == "/"
                and self.user_expr(test.func.value)):
            return [("notAbs", None)]
        if isinstance(test, ast.Call) and dotted(test.func) in ABS_CALLS and len(test.args) == 1 and self.user_expr(test.args[0]):
            return [("notAbs", None)]
        # not value.startswith(base + sep)  /  not value.startswith(base)
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            call = test.operand
            if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "startswith"
                    and len(call.args) == 1 and not call.keywords):
                value = self.string(call.func.value)
                if value[0] == "path":
                    if self.base_plus_sep(call.args[0]):
                        return [("sepPrefix", value[1])]
                    if self._param_base(call.args[0]):
                        return [("strPrefix", value[1])]
        return None

    def find_sinks(self, statement, index):
        for node in ast.walk(statement):
            if is_open_call(node):
                if not node.args:
                    self.fail("open() without a path argument", node)
                value = self.string(node.args[0])
                if value[0] == "param":
                    self.fail("open() of an argument with no base directory", node)
                if value[0] != "path":
                    self.fail("open() of a value that is not a joined path", node)
                self.sinks.append(Sink(len(self.sinks), node.lineno, value[1], self.join_mode, list(self.guards), list(self.dropped),
                                       index, ast.unparse(node)))
                self.sink_calls.append(node)

    def read(self):
        body = self.node.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            body = body[1:]
        offset = len(self.node.body) - len(body)
        for i, statement in enumerate(body):
            index = i + offset
            if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
                target = statement.targets[0].id
                if target in self.arguments or target in self.constants or target == "open":
                    self.fail("Assignment rebinds an argument, constant or open", statement)
                if has_open(statement.value):
                    self.find_sinks(statement, index)
                    continue
                self.env[target] = self.string(statement.value)
            elif (isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1
                  and isinstance(statement.body[0], ast.Raise)):
                guards = self.rejection(statement.test)
                if guards is None:
                    # Dropping a guard weakens hypotheses: proofs stay sound, and any
                    # counterexample is confirmed by running the real guard.
                    self.dropped.append(ast.unparse(statement.test))
                else:
                    self.guards += guards
            elif isinstance(statement, (ast.Return, ast.Expr, ast.With)):
                # The reader looks only for the sink here; check_function validates everything else
                # in these statements before anything runs.
                if isinstance(statement, ast.With):
                    for item in statement.items:
                        self.find_sinks(item.context_expr, index)
                    if any(has_open(s) for s in statement.body):
                        self.fail("open() nested inside a with-body", statement)
                else:
                    self.find_sinks(statement, index)
            else:
                self.fail(f"Unsupported statement {type(statement).__name__}", statement)
        return self


def module_bindings(tree):
    """How many times each name is bound anywhere in the module (any scope, any binding form but a star import,
    which binds names the module does not list; module_constants refuses those modules)."""
    counts = Counter()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            counts[node.id] += 1
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            counts.update(node.names)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            counts.update((a.asname or a.name).split(".")[0] for a in node.names)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            counts[node.name] += 1
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
            counts[node.name] += 1
        elif isinstance(node, ast.MatchMapping) and node.rest:
            counts[node.rest] += 1
    return counts


def module_constants(tree):
    """Module-level names assigned a string literal and bound nowhere else in the module.

    A name that is also rebound (a later assignment, `global`, an import, a loop target, ...)
    has a runtime value the model does not know, so it is not a constant. A star import
    (`from x import *`) may bind any name, so a module with one has no constants.
    """
    if star_import(tree) is not None:
        return {}
    bindings = module_bindings(tree)
    out = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
                and bindings[node.targets[0].id] == 1):
            out[node.targets[0].id] = node.value.value
    return out


def star_import(tree):
    """The module's first `from x import *` (Python allows it only at module level), or None."""
    stars = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names)]
    return min(stars, key=lambda n: n.lineno, default=None)


def has_open(node):
    return any(is_open_call(n) for n in ast.walk(node))


def extract(tree, path, node, source_text):
    args = node.args
    if (isinstance(node, ast.AsyncFunctionDef) or node.decorator_list or args.vararg or args.kwarg
            or args.kwonlyargs or args.defaults):
        raise Unsupported("Only undecorated functions with plain positional arguments are modeled")
    constants = module_constants(tree)
    reader = Reader(node, constants, star_import(tree)).read()
    # The whole def, not only the body: an open() in an annotation runs when the def statement runs.
    stray = [n for n in ast.walk(node) if is_open_call(n) and all(n is not c for c in reader.sink_calls)]
    if stray:
        raise Unsupported(f"open() call outside the modeled statements (line {stray[0].lineno})")
    if not reader.sinks:
        raise Unsupported("open() call outside the modeled statements")
    if len(reader.sinks) > 1:
        raise Unsupported("More than one open() in a function is not modeled yet")
    if reader.user is None or reader.base is None:
        raise Unsupported("No untrusted argument joined onto a base directory")
    kind, value = reader.base
    if kind == "param" and value == reader.user:
        raise Unsupported(f"Argument {value} is both the base directory and the untrusted path")
    extra = set(reader.arguments) - {reader.user} - ({value} if kind == "param" else set())
    if extra:
        raise Unsupported(f"Unmodeled arguments {sorted(extra)}")
    if kind == "const" and not clean_base(value):
        raise Unsupported(f"Constant base {value!r} is not a clean absolute path")
    check_function(node)        # nothing of the function runs unless its whole body is in the modeled subset
    rebound = untrusted_binding(tree, node)
    if rebound:
        raise Unsupported(rebound)
    used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} & set(constants)
    return Model(path, node.name, node.lineno, reader.arguments, value if kind == "param" else None,
                 value if kind == "const" else None, reader.user, reader.sinks,
                 ast.get_source_segment(source_text, node) or ast.unparse(node),
                 {k: constants[k] for k in sorted(used)}, node)


def clean_base(value):
    return value.startswith("/") and value != "/" and all(s not in {"", ".", ".."} for s in value[1:].split("/"))


def segments(path):
    return [] if path == "/" else path[1:].split("/")


# ------------------------------------------------------------ Python mirror

def split_user(user):
    return (True, user[1:].split("/")) if user.startswith("/") else (False, user.split("/"))


def m_normalize(segs):
    acc = []
    for s in segs:
        if s in {"", "."}:
            continue
        acc = acc[:-1] if s == ".." else acc + [s]
    return acc


def m_value(kind, join, base, user):
    absolute, segs = split_user(user)
    if join == "concat":
        raw = base + ([""] + segs if absolute else segs)
    else:
        raw = segs if absolute else base + segs
    return raw if kind == "raw" else m_normalize(raw)


def m_render(p):
    return "/" if not p else "".join("/" + s for s in p)


def m_guard(kind, arg, join, base, user):
    absolute, segs = split_user(user)
    if kind == "notAbs":
        return not absolute
    if kind == "noDotDot":
        return ".." not in segs
    value = m_value(arg, join, base, user)
    if kind == "sepPrefix":
        return value[:len(base)] == base and len(base) < len(value)
    if kind == "strPrefix":
        return m_render(value).startswith(m_render(base))
    raise ValueError(kind)


def contained(base, opened):
    return opened[:len(base)] == base


# --------------------------------------------------------------- execution

class Opened(Exception):
    def __init__(self, path):
        super().__init__(path)
        self.path = path


def _record_open(path, *args, **kwargs):
    raise Opened(path)


STUB_PATH = SimpleNamespace(join=posixpath.join, normpath=posixpath.normpath, abspath=posixpath.normpath,
                            realpath=posixpath.normpath, isabs=posixpath.isabs, sep="/")
STUB_OS = SimpleNamespace(path=STUB_PATH, sep="/")
SAFE_BUILTINS = {"open": _record_open, "ValueError": ValueError, "PermissionError": PermissionError,
                 "FileNotFoundError": FileNotFoundError, "Exception": Exception, "str": str, "len": len}

# ------------------------------------------------------------ what may run
# The constructs the reader models. check_function refuses everything else before any code runs.
PATH_FUNCTIONS = ("join", "normpath", "realpath", "abspath", "isabs")   # the functions STUB_PATH provides
PATH_CALLS = {("os", "path", f) for f in PATH_FUNCTIONS} | {("posixpath", f) for f in PATH_FUNCTIONS}
SEP_NAMES = {("os", "sep"), ("posixpath", "sep")}
STRING_METHODS = {"startswith"}
FILE_METHODS = {"read", "readline", "readlines", "write"}   # on what open() returns; the recording open raises first
CONSTRUCTS = {ast.For: "A for loop", ast.AsyncFor: "A for loop", ast.While: "A while loop", ast.Try: "A try statement",
              ast.Import: "An import", ast.ImportFrom: "An import", ast.FunctionDef: "A nested function",
              ast.AsyncFunctionDef: "A nested function", ast.ClassDef: "A class definition", ast.Lambda: "A lambda",
              ast.ListComp: "A comprehension", ast.SetComp: "A comprehension", ast.DictComp: "A comprehension",
              ast.GeneratorExp: "A generator expression", ast.Subscript: "A subscript",
              ast.NamedExpr: "An assignment expression (:=)", ast.Starred: "Star-arguments (*)",
              ast.IfExp: "A conditional expression", ast.Await: "await", ast.Yield: "yield", ast.YieldFrom: "yield",
              ast.Global: "A global declaration", ast.Nonlocal: "A nonlocal declaration", ast.Delete: "del",
              ast.AugAssign: "An augmented assignment", ast.AnnAssign: "An annotated assignment",
              ast.Assert: "assert", ast.Pass: "pass", ast.Break: "break", ast.Continue: "continue",
              ast.Match: "A match statement", ast.AsyncWith: "async with", ast.Dict: "A dict display",
              ast.List: "A list display", ast.Set: "A set display", ast.Tuple: "A tuple"}
if hasattr(ast, "TryStar"):
    CONSTRUCTS[ast.TryStar] = "A try statement"
OPERATORS = {ast.Mult: "*", ast.Pow: "**", ast.Mod: "%", ast.Sub: "-", ast.Div: "/", ast.FloorDiv: "//",
             ast.MatMult: "@", ast.LShift: "<<", ast.RShift: ">>", ast.BitOr: "|", ast.BitXor: "^",
             ast.BitAnd: "&", ast.USub: "unary -", ast.UAdd: "unary +", ast.Invert: "~"}


class _Check:
    """Walk a function body; refuse the first construct outside the modeled subset."""

    def __init__(self, function):
        self.function = function
        self.handles = set()        # names bound by `with open(...) as name`

    def refuse(self, what, node):
        line = getattr(node, "lineno", self.function.lineno)
        raise Unsupported(f"{what} (line {line}) is outside the modeled subset; the function was not run")

    def block(self, statements):
        for statement in statements:
            self.statement(statement)

    def statement(self, s):
        if isinstance(s, ast.Assign):
            if len(s.targets) != 1 or not isinstance(s.targets[0], ast.Name):
                self.refuse("An assignment to anything but one name", s)
            self.name(s.targets[0])
            self.expr(s.value)
        elif isinstance(s, ast.If):
            self.expr(s.test)
            self.block(s.body + s.orelse)
        elif isinstance(s, ast.Raise):
            for part in (s.exc, s.cause):
                if part is not None:
                    self.expr(part)
        elif isinstance(s, ast.Return):
            if s.value is not None:
                self.expr(s.value)
        elif isinstance(s, ast.Expr):
            self.expr(s.value)
        elif isinstance(s, ast.With):
            for item in s.items:
                if not is_open_call(item.context_expr):
                    self.refuse("A with statement that does not open a file", s)
                self.expr(item.context_expr)
                if item.optional_vars is not None:
                    if not isinstance(item.optional_vars, ast.Name):
                        self.refuse("A with target that is not one name", s)
                    self.name(item.optional_vars)
                    self.handles.add(item.optional_vars.id)
            self.block(s.body)
        else:
            self.refuse(CONSTRUCTS.get(type(s), f"The statement {type(s).__name__}"), s)

    def expr(self, e):
        if isinstance(e, ast.Constant):
            return
        if isinstance(e, ast.Name):
            self.name(e)
        elif isinstance(e, ast.Attribute):
            if dotted(e) not in SEP_NAMES:
                self.refuse(f"The attribute .{e.attr}", e)
        elif isinstance(e, ast.Call):
            self.call(e)
        elif isinstance(e, ast.BinOp):
            if not isinstance(e.op, ast.Add):     # + on strings grows linearly; *, ** and % can allocate any size
                self.refuse(f"The operator {OPERATORS.get(type(e.op), type(e.op).__name__)}", e)
            self.expr(e.left)
            self.expr(e.right)
        elif isinstance(e, ast.UnaryOp):
            if not isinstance(e.op, ast.Not):
                self.refuse(f"The operator {OPERATORS.get(type(e.op), type(e.op).__name__)}", e)
            self.expr(e.operand)
        elif isinstance(e, ast.BoolOp):
            for value in e.values:
                self.expr(value)
        elif isinstance(e, ast.Compare):
            for part in [e.left, *e.comparators]:
                self.expr(part)
        elif isinstance(e, ast.JoinedStr):
            for value in e.values:
                self.expr(value)
        elif isinstance(e, ast.FormattedValue):
            if e.format_spec is not None:           # a width in a format spec can pad to any size
                self.refuse("An f-string format spec", e)
            self.expr(e.value)
        else:
            self.refuse(CONSTRUCTS.get(type(e), f"The expression {type(e).__name__}"), e)

    def call(self, c):
        for argument in c.args:
            if isinstance(argument, ast.Starred):
                self.refuse("Star-arguments (*)", c)
            self.expr(argument)
        for keyword in c.keywords:
            if keyword.arg is None:
                self.refuse("Star-arguments (**)", c)
            self.expr(keyword.value)
        f = c.func
        if isinstance(f, ast.Name):
            if f.id not in SAFE_BUILTINS:
                self.refuse(f"A call to {f.id}()", c)
        elif isinstance(f, ast.Attribute):
            if dotted(f) in PATH_CALLS:
                return
            if f.attr in STRING_METHODS or (f.attr in FILE_METHODS and (
                    is_open_call(f.value) or (isinstance(f.value, ast.Name) and f.value.id in self.handles))):
                self.expr(f.value)
                return
            self.refuse(f"A call to {ast.unparse(f)}()", c)
        else:
            self.refuse(CONSTRUCTS.get(type(f), "A call to a computed function"), c)

    def name(self, n):
        if n.id.startswith("__"):
            self.refuse(f"The name {n.id}", n)


def check_function(node):
    """Raise Unsupported unless every construct in the function is one the reader models.

    Nothing of a scanned function runs before this passes. Allowed: plain positional
    parameters (no decorators, defaults or type parameters); statements: assignment to
    one name, if, raise, return, expression statements, and `with open(...) as name`;
    expressions: names (not starting with "__"), constants, f-strings without format
    specs, `+`, `not`, `and`, `or`, comparisons, os.sep and posixpath.sep; calls: open,
    len, str, ValueError, PermissionError, FileNotFoundError, Exception, os.path and
    posixpath join/normpath/realpath/abspath/isabs, the str method startswith, and
    read/readline/readlines/write on the object open() returns (never reached: the
    recording open raises). Everything else (loops, comprehensions, lambdas, nested
    definitions, classes, try, imports, subscripts, other attributes including every one
    starting with "_", star-arguments, other operators such as * ** %) is refused.
    Annotations are not checked: compile_function removes them, so they never run.
    """
    args = node.args
    if (not isinstance(node, ast.FunctionDef) or node.decorator_list or args.vararg or args.kwarg or args.kwonlyargs
            or args.defaults or args.kw_defaults or getattr(node, "type_params", None)):
        raise Unsupported("Only undecorated functions with plain positional arguments are modeled")
    try:
        _Check(node).block(node.body)
    except RecursionError:
        raise Unsupported("Expressions nested too deeply to check; the function was not run") from None


def compile_function(model, node=None):
    """Compile one function against the stubs, only after check_function accepts its exact tree."""
    node = copy.deepcopy(node or model.node)
    check_function(node)
    for argument in node.args.posonlyargs + node.args.args:
        argument.annotation = None            # annotations would run when the def executes
    node.returns = None
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"__builtins__": SAFE_BUILTINS, "os": STUB_OS, "posixpath": STUB_PATH, **model.constants}
    exec(compile(module, f"<tq-security:{model.path}:{model.name}>", "exec", dont_inherit=True), namespace)
    return namespace[node.name]


def run(function, model, base_text, user):
    args = [base_text if a == model.base_param else user for a in model.arguments]
    try:
        function(*args)
    except Opened as opened:
        return ("opened", opened.path)
    except (ValueError, PermissionError, FileNotFoundError) as exc:
        return ("rejected", type(exc).__name__)
    except Exception as exc:  # noqa: BLE001 - any other error is inconclusive
        return ("error", f"{type(exc).__name__}: {exc}")
    return ("returned", None)


def bounded_inputs(base):
    alphabet = ["..", ".", "", "x", base[-1] + "2" if base else "x2"]
    for length in range(1, 5):
        for segs in itertools.product(alphabet, repeat=length):
            for absolute in (False, True):
                yield ("/" if absolute else "") + "/".join(segs)


def falsify(model, function=None, node=None):
    """Run the real extracted body on bounded inputs; compare with the model.

    `compared` counts the runs that reached open(): only those compare the model's opened
    path and guard decisions with the code. A result with compared == 0 backs nothing.
    """
    function = function or compile_function(model, node)
    base_text = model.base_const or DEFAULT_BASE
    base = segments(base_text)
    seen = set()
    rows = {s.index: {"counterexample": None, "mismatches": []} for s in model.sinks}
    runs = inconclusive = compared = 0
    for user in bounded_inputs(base):
        if user in seen:
            continue
        seen.add(user)
        runs += 1
        outcome, detail = run(function, model, base_text, user)
        if outcome == "error":
            inconclusive += 1
            continue
        compared += outcome == "opened"
        for sink in model.sinks:
            row = rows[sink.index]
            allowed = all(m_guard(kind, arg, sink.join, base, user) for kind, arg in sink.guards)
            predicted = m_normalize(m_value(sink.value, sink.join, base, user))
            if outcome == "opened":
                actual = m_normalize(segments(posixpath.normpath(detail)) if detail.startswith("/") else [])
                # Dropped guards can only make the code reject more, so an input the modeled
                # guards reject must not reach open() whether or not guards were dropped.
                if not allowed:
                    row["mismatches"].append({"input": user, "reason": "model guards reject; code opened"})
                if actual != predicted:
                    row["mismatches"].append({"input": user, "reason": "opened path differs from model",
                                              "actual": detail, "model": m_render(predicted)})
                if not contained(base, actual) and row["counterexample"] is None:
                    row["counterexample"] = {"base": base_text, "input": user, "opened": detail,
                                             "resolved": posixpath.normpath(detail),
                                             "guards": [[k, a] for k, a in sink.guards]}
            # Code that rejects more than the model (e.g. a substring ".." test) is fine: proofs
            # assume only the weaker modeled guards.
    for row in rows.values():
        row["mismatches"] = row["mismatches"][:5]
    return {"runs": runs, "inconclusive": inconclusive, "compared": compared, "sinks": rows}


# ------------------------------------------------------------------- Lean

def lean_list(items):
    return "[" + ",".join(json.dumps(s) for s in items) + "]"


def lean_user(user):
    absolute, segs = split_user(user)
    return f"⟨{'true' if absolute else 'false'}, {lean_list(segs)}⟩"


def lean_guard(kind, arg, join, base, user):
    if kind in {"notAbs", "noDotDot"}:
        return f"{kind} {user}"
    return f"{kind} {base} (evalVal .{join} .{arg} {base} {user})"


def proof_rule(sink):
    kinds = set(sink.guards)
    if sink.join == "concat" and ("noDotDot", None) in kinds:
        return "safe_of_noDotDot_concat"
    if sink.join == "posix" and ("notAbs", None) in kinds and ("noDotDot", None) in kinds:
        return "safe_of_notAbs_noDotDot"
    if ("sepPrefix", "norm") in kinds:
        return "safe_of_sepPrefix_norm"
    return None


def theorem_name(model, sink, suffix, taken=()):
    """A Lean identifier for one sink's theorem: ASCII, starts with a letter, and not in `taken`.

    Paths and Python names are mapped to [A-Za-z0-9_], so different files can map to the same
    stem (a-b/x.py and a_b/x.py); a numeric suffix keeps the names in one Proof.lean distinct.
    """
    stem = re.sub(r"[^A-Za-z0-9_]", "_", f"{model.path[:-3]}__{model.name}")
    name = f"{stem}_open{sink.index}_{suffix}"
    if not re.match(r"[A-Za-z]", name):
        name = "m_" + name
    unique, n = name, 2
    while unique in taken:
        unique, n = f"{name}_{n}", n + 1
    return unique


def sink_theorems(model, sink, counterexample, taken=()):
    """Return (declaration, theorem name, status) for one sink.

    A proof states every modeled guard of the code as a hypothesis, so the theorem's
    precondition is exactly what the code checks (in the model) before open().
    `taken` holds the theorem names already declared in the same Lean file.
    """
    rule = proof_rule(sink)
    if rule:
        name = theorem_name(model, sink, "contained", taken)
        const = model.base_const is not None
        base = lean_list(segments(model.base_const)) if const else "base"
        hyps = [f"(g{i} : {lean_guard(k, a, sink.join, base, 'u')} = true)" for i, (k, a) in enumerate(sink.guards)]
        index = {ka: f"g{i}" for i, ka in reversed(list(enumerate(sink.guards)))}
        clean = "(by decide)" if const else "hb"
        if rule == "safe_of_notAbs_noDotDot":
            proof = f"{rule} .{sink.value} {base} u {clean} {index[('notAbs', None)]} {index[('noDotDot', None)]}"
        elif rule == "safe_of_noDotDot_concat":
            proof = f"{rule} .{sink.value} {base} u {clean} {index[('noDotDot', None)]}"
        else:
            proof = f"{rule} .{sink.join} .{sink.value} {base} u {index[('sepPrefix', 'norm')]}"
        binders = "(u : UserPath)" if const else "(base : List String) (u : UserPath) (hb : CleanPath base)"
        decl = (f"theorem {name} {binders}\n    {' '.join(hyps)} :\n"
                f"    Contained {base} (normalize (evalVal .{sink.join} .{sink.value} {base} u)) :=\n  {proof}")
        return decl, name, "proved"
    if counterexample:
        name = theorem_name(model, sink, "escapes", taken)
        base = lean_list(segments(counterexample["base"]))
        user = lean_user(counterexample["input"])
        conj = [f"{lean_guard(k, a, sink.join, base, user)} = true" for k, a in sink.guards]
        conj.append(f"{base}.isPrefixOf (normalize (evalVal .{sink.join} .{sink.value} {base} {user})) = false")
        decl = f"theorem {name} :\n    " + " ∧\n    ".join(conj) + " := by decide"
        return decl, name, "vulnerable"
    return None, None, "unknown"


def lean_file(declarations, names):
    return (LIBRARY + "\nset_option linter.unusedVariables false\nnamespace TruthQuotient.PathSafety\n\n" + "\n\n".join(declarations)
            + "\n\nend TruthQuotient.PathSafety\n\n"
            + "\n".join(f"#print axioms TruthQuotient.PathSafety.{n}" for n in names) + "\n")


def check_lean(path, lean, names):
    return backend.check_proof(path, lean, [f"PathSafety.{n}" for n in names])


# -------------------------------------------------------------------- fixes

FIX_NAME = "_tq_resolved"


def fix_guard(path_expr, base_expr):
    """The three lines a fix inserts before the sink.

    Both sides are resolved with realpath, so a base directory that is itself a symlink keeps
    working. In the lexical model realpath is normpath and the base is clean, so realpath(base)
    is the base and the guard is a separator-aware prefix check on the normalized path.
    """
    return (f"{FIX_NAME} = os.path.realpath({path_expr})\n"
            f"if not {FIX_NAME}.startswith(os.path.join(os.path.realpath({base_expr}), '')):\n"
            f"    raise PermissionError('path escapes the base directory')\n")


def fix_base(model):
    return model.base_param or next(k for k, v in model.constants.items() if v == model.base_const)


def synthesize_fix(model, sink):
    """Insert a separator-aware containment check on the resolved path before the sink."""
    node = copy.deepcopy(model.node)
    target = node.body[sink.statement]
    calls = [n for n in ast.walk(target) if is_open_call(n) and n.lineno == sink.line]
    if not calls:
        raise Unsupported("Cannot locate the sink to patch")
    original = calls[0].args[0]
    calls[0].args[0] = ast.Name(FIX_NAME, ast.Load())
    node.body[sink.statement:sink.statement] = ast.parse(fix_guard(ast.unparse(original), fix_base(model))).body
    ast.fix_missing_locations(node)
    return node


def text_edit(text, model, sink):
    """Edit only the sink statement's lines, preserving the rest of the file's formatting."""
    lines = text.splitlines(keepends=True)
    statement = model.node.body[sink.statement]
    calls = [n for n in ast.walk(statement) if is_open_call(n) and n.lineno == sink.line]
    arg = calls[0].args[0]
    if arg.lineno != arg.end_lineno:
        raise Unsupported("Multi-line open() argument; patch not generated")
    row = arg.lineno - 1
    raw = lines[row].encode()
    original = raw[arg.col_offset:arg.end_col_offset].decode()
    lines[row] = (raw[:arg.col_offset] + FIX_NAME.encode() + raw[arg.end_col_offset:]).decode()
    indent = re.match(r"[ \t]*", lines[statement.lineno - 1]).group(0)
    guard = [indent + line + "\n" for line in fix_guard(original, fix_base(model)).splitlines()]
    lines[statement.lineno - 1:statement.lineno - 1] = guard
    return "".join(lines)


def same_function(text, name, node):
    tree = ast.parse(text)
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    return len(found) == 1 and ast.dump(found[0]) == ast.dump(ast.parse(ast.unparse(node)).body[0])


# --------------------------------------------------------------------- scan

def exclusions(root, output):
    """Paths the snapshot leaves out: the tool's own output directory, and --output when it lies in the worktree.

    Nothing else is excluded, so code under data/ in the scanned repository is scanned. An --output in the
    worktree (or the worktree itself) that holds tracked files is refused: the scan would leave those files
    out, and the artifacts could overwrite them.
    """
    out = [OUTPUT_DIR]
    try:
        relative = Path(output).resolve().relative_to(root)
    except ValueError:
        return tuple(out)
    listed = subprocess.run(["git", "--literal-pathspecs", "-C", str(root), "ls-files", "--cached", "-z", "--",
                             relative.as_posix()], capture_output=True, check=True).stdout
    tracked = [os.fsdecode(p) for p in listed.split(b"\0") if p]
    if tracked:
        more = f" and {len(tracked) - 1} more" if len(tracked) > 1 else ""
        raise ValueError(f"--output {output} is inside the worktree and holds tracked files ({tracked[0]}{more}). "
                         "The scan leaves --output out of the snapshot, so they would not be checked, and the "
                         "artifacts could overwrite them; choose a directory that holds no tracked files")
    if relative.parts:
        out.append(relative.as_posix() + "/")
    return tuple(dict.fromkeys(out))


def scope(root, base_ref, files, excluded=(OUTPUT_DIR,)):
    """Return (snapshot, changes, Python files to scan, requested paths that cannot be scanned)."""
    after = snapshot_worktree(root, exclusions=excluded)
    known = set(after.files) | set(after.unknown)
    if files:
        selected = sorted(set(files))
        changes = None
    elif base_ref:
        before = snapshot_commit(root, base_ref, exclusions=excluded)
        changes = compare(before, after)
        changed = changes["added"] + changes["modified"]
        selected = python_impact(root, after, changed)["possibly_affected_python_paths"]
    else:
        changes = None
        selected = sorted(p for p in known if p.endswith(".py"))
    scanned = [p for p in selected if p.endswith(".py") and p in known]
    return after, changes, scanned, [p for p in selected if p not in scanned]


def selects(functions, name):
    """Whether --function selects an open() that runs in the definition with this dotted path: it does when the
    name or the dotted path of that definition or of any definition around it is in `functions` (Store,
    Store.read and read all select an open() in method Store.read; outer and inner one in outer.inner)."""
    parts = name.split(".")
    return any(part in functions for part in parts) or any(".".join(parts[:i]) in functions for i in range(2, len(parts) + 1))


def definitions(node, prefix=""):
    """Yield (dotted path, node) for every function, method and class inside `node`, at any depth. Iterative."""
    stack = [(node, prefix)]
    while stack:
        current, path = stack.pop()
        for child in ast.iter_child_nodes(current):
            if isinstance(child, DEFINITIONS):
                name = f"{path}.{child.name}" if path else child.name
                yield name, child
                stack.append((child, name))
            else:
                stack.append((child, path))


def selects_function(functions, node):
    """Whether --function selects top-level function `node`. Its row covers every open() in it, so it is selected
    when a NAME names it, or selects an open() in the body of a definition inside it (outer.inner, inner)."""
    return selects(functions, node.name) or any(selects(functions, name) and any(has_open(s) for s in inner.body)
                                                for name, inner in definitions(node, node.name))


def unmodeled_opens(tree, path, functions=None):
    """Unknown rows for the open() calls that the per-function analysis does not reach.

    That is every open() outside a top-level function: in methods, class bodies, functions
    defined inside other blocks, and module-level code. Top-level functions get their own
    row in analyze(), which covers functions nested inside them. Only the body of a definition
    runs in its own scope: an open() in a decorator, default value, annotation, base class or
    class keyword runs in the enclosing scope, and is reported for that scope. An open() in the
    body of a lambda runs when the lambda is called, and one in a generator expression (except
    its first iterable) when the generator is consumed; the row says which.
    """
    top = {id(n) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    rows = []

    def visit(node, chain, deferred=()):
        if id(node) in top:
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inner = chain + [node]
            body = {id(s) for s in node.body}
            for child in ast.iter_child_nodes(node):
                if id(child) in body:
                    visit(child, inner)
                else:
                    visit(child, chain, deferred)
            return
        if isinstance(node, ast.Lambda):
            visit(node.args, chain, deferred)       # default values run where the lambda is defined
            visit(node.body, chain, ("a lambda", *deferred))
            return
        if isinstance(node, ast.GeneratorExp):
            first = node.generators[0]
            visit(first.iter, chain, deferred)      # the first iterable runs where the generator is made
            for child in [node.elt, first.target, *first.ifs, *node.generators[1:]]:
                visit(child, chain, ("a generator expression", *deferred))
            return
        if is_open_call(node):
            rows.append(unmodeled_row(path, node, chain, deferred))
        for child in ast.iter_child_nodes(node):
            visit(child, chain, deferred)

    visit(tree, [])
    if functions:
        rows = [r for r in rows if r["function"] and selects(functions, r["function"])]
    return rows


def unmodeled_row(path, call, chain, deferred=()):
    name = ".".join(n.name for n in chain) or None
    if not chain:
        where = "module-level code"
    elif isinstance(chain[-1], ast.ClassDef):
        where = f"the body of class {name}"
    elif len(chain) > 1 and isinstance(chain[-2], ast.ClassDef):
        where = f"method {name}"
    else:
        where = f"function {name}, which is not defined at the top level of the module"
    for kind in reversed(deferred):         # outermost first, so the innermost comes first in the text
        where = f"the body of {kind} in {where}"
    return {"file": path, "function": name, "line": call.lineno, "status": "unknown",
            "reason": f"open() in {where} is not modeled; only top-level functions are analyzed"}


NOT_COMPARED = "The bounded runs never compared the model with the code: no run reached open() ({} of {} runs were inconclusive)"


def analyze(root, base_ref=None, files=None, functions=None, lean=None, output=Path("data/cache/security-check/latest"),
            apply=False):
    root = Path(root).resolve()
    output = Path(output)
    excluded = exclusions(root, output)
    snapshot, changes, selected, missing = scope(root, base_ref, files, excluded)
    view = SourceView(root, snapshot)
    output.mkdir(parents=True, exist_ok=True)
    rows, declarations, names, fixes = [], [], [], {}
    defined = set()     # the dotted path of every definition at any depth: what a --function NAME can match
    unread = 0          # files that could not be parsed: --function cannot tell what they define
    for path in selected:
        try:
            raw = view.read(path)
            text = raw.decode()
            tree = ast.parse(raw, filename=path)
        except RecursionError:
            # Python 3.11's parser gives up on deep nesting that 3.12 and later parse (and the reader then refuses).
            rows.append({"file": path, "function": None, "status": "unknown",
                         "reason": "Expressions nested too deeply to parse; nothing in this file was analyzed"})
            unread += 1
            continue
        except (Unsupported, SyntaxError, UnicodeDecodeError, ValueError) as exc:
            rows.append({"file": path, "function": None, "status": "unknown", "reason": str(exc) or type(exc).__name__})
            unread += 1
            continue
        file_rows = []
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not has_open(node):
                continue
            if functions and not selects_function(functions, node):
                continue
            row = {"file": path, "function": node.name, "line": node.lineno}
            try:
                model = extract(tree, path, node, text)
                search = falsify(model)
            except Unsupported as exc:
                file_rows.append({**row, "status": "unknown", "reason": str(exc)})
                continue
            except RecursionError:
                file_rows.append({**row, "status": "unknown", "reason": "Expressions nested too deeply to analyze"})
                continue
            row.update({"base": model.base_const or f"parameter {model.base_param}",
                        "untrusted_argument": model.user_param, "bounded_runs": search["runs"],
                        "inconclusive_runs": search["inconclusive"], "compared_runs": search["compared"], "sinks": []})
            for sink in model.sinks:
                found = search["sinks"][sink.index]
                entry = {"line": sink.line, "call": sink.expression, "value": sink.value, "join": sink.join,
                         "guards": [[k, a] for k, a in sink.guards], "unmodeled_guards": sink.dropped_guards}
                if found["mismatches"]:
                    entry.update(status="unknown", reason="Model and execution disagree", mismatches=found["mismatches"])
                    row["sinks"].append(entry)
                    continue
                if not search["compared"]:
                    entry.update(status="unknown", reason=NOT_COMPARED.format(search["inconclusive"], search["runs"]))
                    row["sinks"].append(entry)
                    continue
                decl, name, status = sink_theorems(model, sink, found["counterexample"], names)
                if status == "proved" and found["counterexample"]:
                    entry.update(status="unknown", reason="Proof rule applies but execution escaped; translator distrusted",
                                 counterexample=found["counterexample"])
                    row["sinks"].append(entry)
                    continue
                entry.update(status=status, theorem=f"TruthQuotient.PathSafety.{name}" if name else None,
                             rule=proof_rule(sink))
                if found["counterexample"]:
                    entry["counterexample"] = found["counterexample"]
                if decl:
                    declarations.append(decl)
                    names.append(name)
                if status == "vulnerable":
                    entry["fix"] = propose_fix(model, sink, text, declarations, names)
                    fixes.setdefault(path, []).append((model, sink, entry["fix"]))
                row["sinks"].append(entry)
            file_rows.append(row)
        defined.update(name for name, _ in definitions(tree))
        try:
            unmodeled = unmodeled_opens(tree, path, functions)
        except RecursionError:
            # The walk recurses once per nesting level, and Python 3.12 and later parse deeper than that. Under
            # --function, its rows can matter only if NAME selects a definition outside the top-level functions.
            outside = ast.Module(body=[n for n in tree.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))],
                                 type_ignores=[])
            if not functions or any(selects(functions, name) for name, _ in definitions(outside)):
                rows.append({"file": path, "function": None, "status": "unknown",
                             "reason": "Expressions nested too deeply to search this file for open() outside top-level "
                                       "functions; any such call was not analyzed"})
        else:
            file_rows += unmodeled
        rows += sorted(file_rows, key=lambda r: r["line"])
    for path in missing:
        rows.append({"file": path, "function": None, "status": "unknown",
                     "reason": "Not scanned: not a Python file in the snapshot (missing, ignored by Git, "
                               "or in the tool's output directory)"})
    for name in sorted(set(functions or ())):
        if not any(selects([name], d) for d in defined):
            found = (f"No function in the scanned files that could be read matches this name; {unread} "
                     f"{'file' if unread == 1 else 'files'} could not be read and may define it" if unread
                     else "No function in the scanned files matches this name")
            rows.append({"file": None, "function": name, "status": "unknown",
                         "reason": found + " (--function NAME selects the open() calls in the body of every function, "
                                   "method or class, at any depth, whose name or dotted path, such as Class.method or "
                                   "outer.inner, is NAME)"})
    proof_path = output / "Proof.lean"
    proof_path.write_text(lean_file(declarations, names), encoding="utf-8")
    check = check_lean(proof_path, lean, names) if names else {"status": "checked", "theorems": {}}
    accepted = check.get("status") == "checked"
    for row in rows:
        for entry in row.get("sinks", []):
            if entry.get("theorem") and not accepted:
                entry["lean"] = "unchecked: " + check.get("reason", "unknown")
                if entry["status"] == "proved":
                    entry["status"] = "unknown"
                    entry["reason"] = "Lean did not check the proof: " + check.get("reason", "unknown")
            elif entry.get("theorem"):
                entry["lean"] = "checked"
            fix = entry.get("fix")
            if fix and fix.get("theorem"):
                fix["lean"] = "checked" if accepted else "unchecked"
                if not accepted:
                    fix["status"] = "unknown"
                    fix["reason"] = "Lean did not check the proof: " + check.get("reason", "unknown")
    applied, patches = [], []
    for path, items in fixes.items():
        original = view.read(path).decode()
        text = original
        done = []
        for model, sink, fix in sorted(items, key=lambda item: -item[1].line):
            if fix.get("status") != "proved":
                continue
            tree = ast.parse(text)
            node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == model.name)
            current = extract(tree, path, node, text)
            text = text_edit(text, current, current.sinks[0])
            done.append(f"{path}:{model.name}")
        if text != original:
            patches.append("".join(difflib.unified_diff(original.splitlines(keepends=True), text.splitlines(keepends=True),
                                                        f"a/{path}", f"b/{path}")))
            if apply and accepted:
                (root / path).write_bytes(text.encode("utf-8"))
                applied += done
    (output / "fixes.patch").write_text("".join(patches), encoding="utf-8")
    statuses = [e["status"] for r in rows for e in r.get("sinks", [])] + [r["status"] for r in rows if "status" in r]
    report = {"property": "path containment at open(): the opened file lies under the function's base directory "
                          "(lexical POSIX path model)",
              "scope": {"worktree_root": snapshot.root, "base": base_ref, "changes": changes, "files": selected,
                        "functions": functions, "excluded": list(excluded)},
              "functions": rows, "lean": check, "applied_fixes": applied, "trusted": TRUST,
              "summary": {s: statuses.count(s) for s in ("proved", "vulnerable", "unknown")},
              "whole_application_secure": False}
    (output / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (output / "report.txt").write_text(render(report), encoding="utf-8")
    return report


def propose_fix(model, sink, text, declarations, names):
    """Synthesize a guard, re-analyze the fixed function, and prove it before offering it.

    The proof is about containment in the model: it does not show that the fixed function
    behaves like the original on inputs that stay inside the base.
    """
    imports_os = any(isinstance(n, ast.Import) and any(a.name == "os" and a.asname is None for a in n.names)
                     for n in ast.parse(text).body)
    if not imports_os:
        return {"status": "unknown", "reason": "The fix uses os.path, but the module does not import os"}
    node = synthesize_fix(model, sink)
    try:
        fixed_model = extract(ast.parse(text), model.path, node, text)
        fixed_model.constants = model.constants
        search = falsify(fixed_model, None, node)
    except Unsupported as exc:
        return {"status": "unknown", "reason": f"Fixed function leaves the subset: {exc}"}
    target = [s for s in fixed_model.sinks if s.line == sink.line or s.expression.startswith("open(" + FIX_NAME)]
    if not target:
        return {"status": "unknown", "reason": "Patched sink not found"}
    fixed_sink = target[0]
    found = search["sinks"][fixed_sink.index]
    if found["counterexample"] or found["mismatches"]:
        return {"status": "unknown", "reason": "Fix did not survive the bounded search", "search": found}
    if not search["compared"]:
        return {"status": "unknown", "reason": NOT_COMPARED.format(search["inconclusive"], search["runs"])}
    stem_model = SimpleNamespace(path=model.path, name=model.name + "_fixed", base_const=model.base_const)
    decl, name, status = sink_theorems(stem_model, fixed_sink, None, names)
    if status != "proved":
        return {"status": "unknown", "reason": "No proof rule for the fix"}
    declarations.append(decl)
    names.append(name)
    try:
        edited = text_edit(text, model, sink)
    except Unsupported as exc:
        return {"status": "unknown", "reason": str(exc)}
    if not same_function(edited, model.name, node):
        return {"status": "unknown", "reason": "Text patch does not parse to the proved function"}
    return {"status": "proved", "theorem": f"TruthQuotient.PathSafety.{name}", "bounded_runs": search["runs"],
            "source": ast.unparse(node)}


def render(report):
    lines = ["Path-containment check (security track)", "",
             f"Property: {report['property']}", f"Scope: {len(report['scope']['files'])} Python file(s)"
             + (f", changed since {report['scope']['base']} and files that may import them" if report['scope']['base']
                else ", whole snapshot")
             + (f"; --function {', '.join(report['scope']['functions'])}" if report["scope"].get("functions") else ""),
             *([f"Excluded from the snapshot (tool output): {', '.join(report['scope']['excluded'])}"]
               if report["scope"].get("excluded") else []),
             f"Lean: {report['lean'].get('status')}" + (f" ({report['lean'].get('reason')})" if report['lean'].get('reason') else ""),
             ""]
    for row in report["functions"]:
        if row["file"]:
            head = row["file"] + (f":{row['line']}" if row.get("line") else "") + (f" {row['function']}" if row["function"] else "")
        else:
            head = f"--function {row['function']}"
        if "sinks" not in row:
            lines.append(f"UNKNOWN     {head}: {row['reason']}")
            continue
        for e in row["sinks"]:
            label = e["status"].upper().ljust(11)
            text = f"{label} {head} -> {e['call']} (line {e['line']})"
            if e["status"] == "vulnerable":
                c = e["counterexample"]
                text += f"\n            exploit: {row['untrusted_argument']}={c['input']!r} opens {c['resolved']} (base {c['base']})"
                fix = e.get("fix", {})
                text += f"\n            fix: {fix.get('status')}" + (f" by {fix.get('theorem')}" if fix.get("status") == "proved" else
                                                                         f" ({fix.get('reason')})")
            elif e["status"] == "proved":
                text += f"\n            {e['theorem']} via {e['rule']}"
            else:
                text += f"\n            {e.get('reason', 'no proof rule and no counterexample in the bounded search')}"
            if e.get("unmodeled_guards"):
                text += f"\n            unmodeled guards (dropped from the proof): {e['unmodeled_guards']}"
            lines.append(text)
    if not report["functions"]:
        where = "the functions selected by --function" if report["scope"].get("functions") else "the scanned files"
        lines.append(f"No open() call in {where}: nothing was checked.")
    s = report["summary"]
    lines += ["", f"proved {s['proved']}, vulnerable {s['vulnerable']}, unknown {s['unknown']}",
              "Whole-application security: not assessed (always false).",
              f"Applied fixes: {', '.join(report['applied_fixes']) or 'none'}"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq security-check",
                                     description="Find or disprove path traversal at open() with Lean-checked results. "
                                                 "Runs extracted functions in this process after checking them against "
                                                 "the modeled subset; not a sandbox.")
    parser.add_argument("--worktree", type=Path, default=Path("."))
    parser.add_argument("--base", help="Only changed/affected files since this commit (omit to scan the whole snapshot)")
    parser.add_argument("--file", action="append")
    parser.add_argument("--function", action="append")
    parser.add_argument("--output", type=Path, default=Path("data/cache/security-check/latest"),
                        help="Artifact directory (default: data/cache/security-check/latest under the current directory)")
    parser.add_argument("--lean")
    parser.add_argument("--apply", action="store_true", help="Write proved fixes into the worktree")
    args = parser.parse_args(argv)
    # Exit 1 means "an exploit was found", so no failure may leave this function as an exception
    # (an uncaught exception also exits with status 1): every failure to run the scan or to show its result exits 2.
    try:
        from .verify_change import find_lean
        report = analyze(args.worktree, args.base, args.file, args.function, find_lean(args.lean), args.output, args.apply)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"tq security-check: {exc}", file=sys.stderr)
        return 2
    except Exception:  # noqa: BLE001 - an internal error; the traceback goes to stderr
        traceback.print_exc()
        print("tq security-check: internal error; nothing was checked", file=sys.stderr)
        return 2
    try:
        text = render(report) + f"Artifacts: {args.output}\n"
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        # A file name the terminal's encoding cannot show is printed with backslash escapes, not an error.
        print(text.encode(encoding, "backslashreplace").decode(encoding), end="")
    except Exception as exc:  # noqa: BLE001 - the scan ran and wrote its artifacts; only the printing failed
        print(f"tq security-check: could not print the report ({exc}); see {args.output / 'report.txt'}",
              file=sys.stderr)
        return 2
    s = report["summary"]
    return 1 if s["vulnerable"] else 2 if s["unknown"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
