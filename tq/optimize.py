"""Close the loop: snapshot -> checked rewrite -> measured choice -> new worktree.

`tq optimize` takes one function in the current worktree (dirty state included)
as its own reference. When that function lowers to `take(sort(posts), k)`, it
builds one candidate rewrite per rule, checks each one, measures each one on the
workload, and applies the fastest, but only if it beats the original.

Every rewrite keeps the original body as the fallback behind a generated guard:

    def top_posts(posts, k):
        if _tq_top_posts_<rule>guard(posts, k):
            return <fast expression>
        <original body, unchanged>

Rules:

- `prefix` (`_tq_<f>_guard`, fast path `posts[:k]`): the synthesized minimum.
  Lean checks, for the source-derived IR, equivalence under condition B and the
  minimum operation count in the declared cost model
  (`optimality.certify_optimum`). The guard's agreement with condition B is
  checked by tests, not proved. The guard scans the whole list in Python; the
  in-the-wild study found it slower than CPython's sort on every workload tried.
- `heap` (`_tq_<f>_heap_guard`, fast path `heapq.nsmallest(k, posts, key=...)`):
  no Lean proof. It rests on the documented heapq contract
  (`nsmallest(k, xs, key=f) == sorted(xs, key=f)[:k]`), which sliced extraction
  lowers to the same IR (an assumption, also run on every small input), and on
  differential tests. The guard admits only plain-int scores and IDs, so rank
  keys are totally ordered (NaN or mixed types make the two disagree), and lists
  with at least HEAP_MIN_N posts and k < n. Its checks run in C, not per element
  in Python. No optimality claim is made: the Lean cost model has no heap
  operation. Its record is `check-record.json`, not a certificate.

Outside each guard, the original body runs, so behavior there is the original's.
Recognizing the exact templates (and nothing else) is a trusted step, like the
rest of the AST lowering.

The guard and the fast path read builtins (`len`, `type`, `all`, ...), `heapq`
and helper names through the target module's globals when they run, and the
heap guard imports `operator.itemgetter`, while tq checks them with the real
builtins and modules. So tq rewrites only a module in this subset of Python
(`SUBSET_RULE`): a module that calls none of exec, eval, compile, setattr,
delattr, globals, locals, vars or __import__; does not reference __builtins__,
__globals__ or sys.modules; does not import importlib. It also refuses a module that binds one of the names the
generated code reads as a module global (at module level, or from a function or
class that declares it `global`), or that contains another form
`name_conflicts` matches: a star import, an import of or from `builtins`, an
import of `sys` or of a module the generated code uses in a class body (`class
C: import heapq as h`), a listed form of dynamic access (`__self__`, `f_globals`, a computed attribute of
a module-global, imported or builtin name, ...), a special method that sets or
deletes an attribute (`__setattr__`, `__delattr__`, `__set__` or `__delete__`, of
any object), a way to install a trace or profile function (`sys.settrace`,
`threading.settrace`, `sys.monitoring`, ...), which can skip the guard, or an
attribute write that could patch one of those names or modules. The match is
syntactic and reads only the target module. Other modules, and routes the match
does not follow (an alias held by a local name or made by assignment, a module
reached through another object, a library function that looks a name up, runs
code from a string or installs a trace function, code objects built at run time
(marshal, the function type), `getattr` called under another name, a special
method that reads an attribute called directly), are assumed not to patch
builtins, `heapq`, `operator` or the target module's names, or to skip the guard.

With `--apply`, the rewrite lands in a new Git worktree on a new branch.
Uncommitted changes to tracked files (including newly added ones) are first
carried over and committed there, so the branch's parent commit holds the
checked function and every file the checks read. Untracked files are never
copied or committed; if the checks read one, `--apply` refuses and names it. If
any step after `git worktree add` fails, the new worktree and its branch are
removed. The user's own checkout is never modified unless `--in-place` is given.
A second pass over the applied tree must recognize the template and stop: the
loop's fixed point.
"""
from __future__ import annotations

import argparse
import __future__
import ast
import builtins
import difflib
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import random
import re
import shutil
import subprocess
import sys

from . import certify as backend
from .merkle import _tree, compare, snapshot_commit, snapshot_worktree
from .optimality import B, certify_optimum
from .python_subset import (FUNCTION_INTERNALS, PREFIX, REFERENCE, SourceView, Unsupported, _Scan, _root, ast_digest,
                            extract, free_names)
from .verify_change import TRUST, TRUST_SLICED, find_lean, toolkit_hashes

SCHEMA = "tq-optimize-v3"
RULES = ("prefix", "heap")
# Below this many posts heapq.nsmallest did not beat sorted()[:k] in our timings (crossover between 100
# and 1,000 posts on CPython 3.13); the guard falls back to the original there. It changes speed only.
HEAP_MIN_N = 512
# The subset of Python a module must stay in to be rewritten: one clause per kind of construct, each matched by
# subset_violations.
SUBSET = {"calls": "calls none of exec, eval, compile, setattr, delattr, globals, locals, vars or __import__",
          "references": "does not reference __builtins__, __globals__ or sys.modules",
          "imports": "does not import importlib"}
SUBSET_RULE = "; ".join(SUBSET.values())
SUBSET_CALLS = ("exec", "eval", "compile", "setattr", "delattr", "globals", "locals", "vars", "__import__")
SUBSET_REFERENCES = ("__builtins__", "__globals__", "sys.modules")
APPLY_TRUST = [
    "Template recognition is trusted: the rewritten function is accepted only if its guard helper is (by AST) the "
    "generated one, its fast branch lowers to the rule's expression, and the remaining body lowers to the reference",
    "Each generated guard is checked against its stated condition on every small input, stress input and workload "
    "case; the prefix guard is not proved equal to the Lean guardB in Lean",
    "Outside each guard the original body runs, so behavior there is the original behavior; exceptions raised inside "
    "the original body are unchanged",
    "The guard and the fast path read builtins, heapq and helper names through the module's globals when they run, "
    "and the heap guard imports operator.itemgetter. tq rewrites only a module in this subset of Python: a module "
    f"that {SUBSET_RULE}. It also refuses a module that binds a name the generated code reads as a module global "
    "(from any scope), or that contains another form name_conflicts matches by syntax: a star import, an import of "
    "or from builtins, an import of sys or of a module the generated code uses in a class body (class C: import "
    "heapq as h), a listed form of dynamic access (__self__, f_globals, a computed attribute of a module-global, "
    "imported or builtin name, ...), a special method that sets or deletes an attribute (__setattr__, __delattr__, "
    "__set__ or __delete__, of any object), a way to install a trace or profile function (sys.settrace, "
    "threading.settrace, sys.monitoring, ...), which can skip the guard, or an attribute write that could patch one "
    "of those names or modules. Other modules are not read, and routes the match does not follow (an alias held by a "
    "local name or made by assignment, a module reached through another object, a library function that looks a "
    "name up, runs code from a string or installs a trace function, code objects built at run time (marshal, the "
    "function type), getattr called under another name, a special method that reads an attribute called directly) "
    "are not detected: both are assumed not to patch builtins, heapq, operator or this module's names, or to skip "
    "the guard",
    "Time, memory and recursion depth are not compared: the guard runs before the fast path or the original body",
]
HEAP_TRUST = ("heap rule: heapq.nsmallest(k, xs, key=f) == sorted(xs, key=f)[:k] for int k >= 0 when the keys are "
              "totally ordered (Python documentation; the C implementation is not modeled). The guard admits only "
              "lists of posts whose score and ID are plain ints, so every key is a pair of ints")
# What each rule's equality with the original rests on (report, record and the TQ-Basis commit trailer).
BASIS = {"prefix": "Lean proof of the IR rewrite under condition B; guard and AST lowering checked by tests, not proved",
         "heap": "heapq documentation contract and differential tests; no Lean proof"}
# Only the prefix rule has Lean proof artifacts, so only its record is called a certificate.
RECORD = {"prefix": "certificate.json", "heap": "check-record.json"}
NAMES_REASON = "Names the generated code reads could resolve in this module to something other than what tq checked"
# Standard-library modules each rule's generated code uses, with the attributes it reads from them. Imports find
# them in sys.modules, so no binding in the target module shadows them, but an attribute write through any name
# bound to one of them patches it for every module (name_conflicts).
GENERATED_MODULES = {"prefix": {}, "heap": {"heapq": ("nsmallest",), "operator": ("itemgetter",)}}
BUILTIN_MODULES = ("builtins", "__builtin__")
# Module attributes that return any loaded module, the builtins included, at run time.
MODULE_LOOKUPS = {"sys": ("modules",), "importlib": ("import_module", "__import__")}
# Attributes, of any object, that hold a namespace: a function's or a frame's globals, a module's or frame's builtins,
# and a builtin function's module (`abs.__self__` is the builtins module, reached with no import).
NAMESPACE_ATTRIBUTES = ("__builtins__", "__globals__", "__self__", "f_builtins", "f_globals", "f_locals")
# Special methods, of any object, that set or delete an attribute, as setattr and delattr do (special_reads).
SETTERS = ("__setattr__", "__delattr__", "__set__", "__delete__")
# Names in sys and threading that install a trace or profile function (assigned, for threading's _trace_hook and
# _profile_hook), and sys.monitoring, which registers such functions too (special_reads). A trace function runs at
# every line and can set f_lineno, which skips the guard: the fast path then runs on any input.
TRACERS = ("settrace", "setprofile", "settrace_all_threads", "setprofile_all_threads", "_settraceallthreads",
           "_setprofileallthreads", "_trace_hook", "_profile_hook", "monitoring")
TRACING = "can install a function that runs at every call or line, which can skip the guard (it can set f_lineno)"


def git(root, *args, check=True, input=None):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          check=check, input=input)


def guard_name(function, rule="prefix"):
    return f"_tq_{function}_guard" if rule == "prefix" else f"_tq_{function}_{rule}_guard"


CONDITION_NAMES = ", ".join(B)


def _fields(representation):
    return ("'score'", "'id'") if representation == "mapping" else ("0", "1")


def guard_source(function, representation, rule="prefix"):
    """One self-contained helper per rule. Do not edit: recognition compares it by AST."""
    if rule == "heap":
        score, uid = _fields(representation)
        return f'''def {guard_name(function, rule)}(posts, k):
    """Generated by `tq optimize`. True when heapq.nsmallest(k, posts, key=...) equals
    sorted(posts, key=...)[:k] by its documented contract and is worth calling: k is an int
    with 0 <= k < len(posts), len(posts) >= {HEAP_MIN_N}, and every score and ID is a plain int,
    so the rank keys are totally ordered. No Lean proof covers this rule; tq checked it with
    differential tests. Do not edit: tq optimize recognizes this helper by its AST."""
    if type(posts) is not list or type(k) is not int or k < 0 or k >= len(posts) or len(posts) < {HEAP_MIN_N}:
        return False
    from operator import itemgetter
    try:
        return (set(map(type, map(itemgetter({score}), posts))) <= {{int}}
                and set(map(type, map(itemgetter({uid}), posts))) <= {{int}})
    except Exception:
        return False
'''
    if representation == "mapping":
        shape = ("type(p) is dict and set(p) == {'score', 'id'} and type(p['score']) is int "
                 "and type(p['id']) is int and p['id'] >= 0")
        uid, key = "p['id']", "(-p['score'], p['id'])"
    else:
        shape = ("type(p) is tuple and len(p) == 2 and type(p[0]) is int and type(p[1]) is int "
                 "and p[1] >= 0")
        uid, key = "p[1]", "(-p[0], p[1])"
    return f'''def {guard_name(function)}(posts, k):
    """Generated by `tq optimize`. True only inside the certificate domain and under
    condition B ({CONDITION_NAMES}): the first min(k, len(posts)) posts are in rank order and
    the last of them outranks every later post. Do not edit; the certificate binds it."""
    if type(posts) is not list or type(k) is not int or k < 0:
        return False
    if not all({shape} for p in posts):
        return False
    if len({{{uid} for p in posts}}) != len(posts):
        return False
    rank = lambda p: {key}
    m = min(k, len(posts))
    if not all(rank(posts[i - 1]) <= rank(posts[i]) for i in range(1, m)):
        return False
    return m == 0 or all(rank(posts[m - 1]) <= rank(posts[i]) for i in range(m, len(posts)))
'''


def expected_guard(rule, values, k):
    """The condition each guard must compute, on in-domain (score, id) value pairs."""
    if rule == "heap":
        return 0 <= k < len(values) and len(values) >= HEAP_MIN_N
    facts = backend.conditions(values, k)
    return all(facts[name] for name in B)


def _function_node(module, name):
    nodes = [n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(nodes) != 1:
        raise Unsupported(f"Expected one top-level function {name}")
    return nodes[0]


def _docstring_count(node):
    body = node.body
    return int(bool(body) and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
               and isinstance(body[0].value.value, str))


def sort_key_source(function_node):
    """The key expression of the single sorted(...) call in the reference body."""
    calls = [n for n in ast.walk(function_node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "sorted"]
    if len(calls) != 1 or len(calls[0].keywords) != 1 or calls[0].keywords[0].arg != "key":
        raise Unsupported("The heap rule needs exactly one sorted(values, key=...) call")
    return ast.unparse(calls[0].keywords[0].value)


def heapq_binding(module):
    """Name under which the module imports the standard-library heapq, or None if it must be added."""
    found = None
    for node in module.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "heapq":
                    found = alias.asname or "heapq"
                elif (alias.asname or alias.name.split(".")[0]) == "heapq":
                    raise Unsupported("The name heapq is bound to another module")
        elif isinstance(node, (ast.ImportFrom, ast.FunctionDef, ast.ClassDef, ast.Assign, ast.AsyncFunctionDef)):
            names = ([a.asname or a.name for a in node.names] if isinstance(node, ast.ImportFrom) else
                     [t.id for t in node.targets if isinstance(t, ast.Name)] if isinstance(node, ast.Assign) else
                     [node.name])
            if "heapq" in names:
                raise Unsupported("The name heapq is bound to something other than the standard-library module")
    return found


def fast_expression(rule, arguments, key=None, heapq_name="heapq"):
    if rule == "prefix":
        return f"{arguments[0]}[:{arguments[1]}]"
    return f"{heapq_name}.nsmallest({arguments[1]}, {arguments[0]}, key={key})"


def _import_insertion_line(module, lines):
    """0-based line after the module docstring and any `from __future__` imports.

    Without either, the line after the leading comment block, so a shebang, a coding
    cookie or a license header stays above the import.
    """
    after = 0
    for node in module.body:
        docstring = (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                     and isinstance(node.value.value, str) and node is module.body[0])
        if docstring or (isinstance(node, ast.ImportFrom) and node.module == "__future__"):
            after = node.end_lineno
        else:
            break
    if not after:
        for number, line in enumerate(lines):
            if line.lstrip().startswith("#"):
                after = number + 1
            elif line.strip():
                break
    return after


def rewrite_module(text, function, arguments, representation, rule="prefix"):
    """Splice the guarded fast path into the original text; everything else is kept byte for byte."""
    module = ast.parse(text)
    if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == guard_name(function, rule)
           for n in module.body):
        raise Unsupported(f"{guard_name(function, rule)} already exists")
    node = _function_node(module, function)
    if "heapq" in arguments and rule == "heap":
        raise Unsupported("A parameter shadows heapq")
    lines = text.splitlines(keepends=True)
    first = node.body[_docstring_count(node)]
    indent = re.match(r"[ \t]*", lines[first.lineno - 1]).group(0)
    if first.col_offset != len(indent):
        raise Unsupported("Function body must start on its own line")
    newline = "\r\n" if lines[first.lineno - 1].endswith("\r\n") else "\n"
    key, heapq_name, add_import = None, "heapq", False
    if rule == "heap":
        key = sort_key_source(node)
        bound = heapq_binding(module)
        heapq_name, add_import = bound or "heapq", bound is None
    fast = [f"{indent}if {guard_name(function, rule)}({arguments[0]}, {arguments[1]}):{newline}",
            f"{indent}    return {fast_expression(rule, arguments, key, heapq_name)}{newline}"]
    helper = guard_source(function, representation, rule).replace("\n", newline)
    start = node.lineno - 1 - len(node.decorator_list)
    gap = [newline, newline] if start and lines[start - 1].strip() else []
    out = lines[:start] + gap + [helper, newline, newline] + lines[start:first.lineno - 1] \
        + fast + lines[first.lineno - 1:]
    if add_import:
        at = _import_insertion_line(module, lines)
        out = out[:at] + ([newline, f"import heapq{newline}"] if at else [f"import heapq{newline}", newline, newline]) + out[at:]
    return "".join(out)


def recognize(view, path, function):
    """Return the template's parts if the function is already a tq-guarded rewrite, else None.

    The function must be `if GUARD(a, k): return FAST` followed by a body that
    lowers to REFERENCE, with GUARD's AST equal to the generated helper for its rule.
    """
    try:
        return _recognize(view, path, function)
    except (Unsupported, SyntaxError, ValueError):
        return None


def _recognize(view, path, function):
    module = view.module(path)
    node = _function_node(module, function)
    body = node.body[_docstring_count(node):]
    if not body or not isinstance(body[0], ast.If):
        return None
    test, branch = body[0], body[0].body
    arguments = [a.arg for a in node.args.posonlyargs + node.args.args]
    call = test.test
    if (test.orelse or len(branch) != 1 or not isinstance(branch[0], ast.Return) or len(arguments) != 2
            or not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or call.keywords
            or [getattr(a, "id", None) for a in call.args] != arguments):
        return None
    rule = next((r for r in RULES if call.func.id == guard_name(function, r)), None)
    if rule is None:
        return None
    # Lower the fallback body and the fast branch separately through the ordinary extractor.
    stripped = ast.parse(ast.unparse(module))
    target = _function_node(stripped, function)
    docstring = target.body[:_docstring_count(target)]
    stripped.body.remove(_function_node(stripped, guard_name(function, rule)))
    fallback_module = ast.Module(body=list(stripped.body), type_ignores=[])
    target.body = docstring + target.body[len(docstring) + 1:]
    fast_module = ast.parse(ast.unparse(fallback_module))
    _function_node(fast_module, function).body = docstring + [branch[0]]
    # The heap rule's fast branch is lowered by its library contract, which only sliced mode models.
    sliced = rule == "heap" or getattr(view, "sliced", False)
    parts = {}
    for label, candidate in [("fallback", fallback_module), ("fast", fast_module)]:
        text = ast.unparse(ast.fix_missing_locations(candidate)) + "\n"
        parts[label] = extract(_Overlay(view, path, text.encode(), sliced), path, function)
    representation = parts["fallback"].representation or parts["fast"].representation
    if representation is None or ast_digest(_function_node(module, guard_name(function, rule))) != ast_digest(
            _function_node(ast.parse(guard_source(function, representation, rule)), guard_name(function, rule))):
        return None
    if parts["fallback"].expression != REFERENCE or parts["fast"].expression != (PREFIX if rule == "prefix"
                                                                                 else REFERENCE):
        return None
    return {"rule": rule, "representation": representation, "fallback": parts["fallback"], "fast": parts["fast"],
            "guard_ast_sha256": ast_digest(_function_node(module, guard_name(function, rule))),
            "assumptions": parts["fast"].assumptions + parts["fallback"].assumptions}


def generated_reads(module, function, rule):
    """Global names the generated guard and the rewritten function read when they run.

    A name the guard binds with its own import statement (`itemgetter`) is local to it;
    that statement reads `__import__` from the builtins.
    """
    guard = _function_node(module, guard_name(function, rule))
    imported = {alias.asname or alias.name.split(".")[0] for node in ast.walk(guard)
                if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}
    reads = (free_names(guard) - imported) | free_names(_function_node(module, function))
    return (reads | {"__import__"}) if imported else reads


def module_names(tree, modules):
    """Each module's own name and every name an `import` statement binds to it, in any scope (`import operator as op`).

    An alias made any other way (`op = operator`) is not followed.
    """
    names = {name: {name} for name in modules}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in names:
                    names[alias.name].add(alias.asname or alias.name)
    return names


def namespace_roots(tree, scan):
    """Names that may hold a module, a builtin or a function of this module: objects whose attributes reach a namespace.

    Every module-global name (`scan.sites`), every name an import statement binds in any scope, and the name of every
    builtin, wherever it is read. A name bound only inside a function, class body, lambda or comprehension, and not
    by an import (a parameter such as `self`, a local variable), is not one of them: an alias held that way is not
    detected.
    """
    imported = {(alias.asname or alias.name).split(".")[0] for node in ast.walk(tree)
                if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}
    return set(scan.sites) | imported | set(vars(builtins))


def namespace_reads(tree, roots):
    """(line, what) for each read, by syntax, of a lookup that reaches any module or a namespace at run time.

    Matched: an attribute in MODULE_LOOKUPS (`s.modules`, `importlib.import_module`) of a name that `module_names`
    binds to its module, as `m.attribute` or `getattr(m, "attribute")`; the same names imported with `from sys import
    modules` or `from importlib import import_module`; an attribute in NAMESPACE_ATTRIBUTES of any object, as
    `x.attribute` or `getattr(x, "attribute")`; and `getattr(x, name)` with a computed name or the name "__dict__",
    where `x` starts with one of `roots` or does not start with a name. `vars(x)` and `x.__dict__` are matched with
    the attribute writes in name_conflicts.
    """
    names = module_names(tree, MODULE_LOOKUPS)

    def lookup(value, attribute):
        if attribute in NAMESPACE_ATTRIBUTES:
            return attribute
        return next((f"{module}.{attribute}" for module, attributes in MODULE_LOOKUPS.items()
                     if attribute in attributes and isinstance(value, ast.Name) and value.id in names[module]), None)

    found = []
    for node in ast.walk(tree):
        what = None
        if isinstance(node, ast.Attribute):
            what = lookup(node.value, node.attr)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr":
            target = node.args[0] if node.args and not isinstance(node.args[0], ast.Starred) else None
            name = node.args[1] if len(node.args) > 1 else None
            literal = name.value if isinstance(name, ast.Constant) and isinstance(name.value, str) else None
            root = _root(target)    # None for no target, a starred one, or one that does not start with a name
            if literal is not None and literal != "__dict__":
                what = lookup(target, literal)
            elif root is None or root in roots:
                what = f"getattr({root or '<object>'}, {repr(literal) if literal else '<computed name>'})"
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module in MODULE_LOOKUPS:
            what = next((f"{node.module}.{alias.name}" for alias in node.names
                         if alias.name in MODULE_LOOKUPS[node.module]), None)
        if what:
            found.append((node.lineno, what))
    return found


def class_body_imports(tree, modules):
    """(line, statement, module, class, attribute) for each import, in any form, of one of `modules` or a submodule of
    it in a class body (`class C: import heapq as h`): the class attribute it binds (C.h) is a name that neither
    `module_names` nor `namespace_roots` follows."""
    found = []
    for owner in ast.walk(tree):
        stack = list(owner.body) if isinstance(owner, ast.ClassDef) else []
        while stack:
            node = stack.pop()
            if isinstance(node, ast.Import):
                found += [(node.lineno, ast.unparse(node), alias.name, owner.name,
                           alias.asname or alias.name.split(".")[0])
                          for alias in node.names if alias.name.split(".")[0] in modules][:1]
            elif isinstance(node, ast.ImportFrom):
                if not node.level and (node.module or "").split(".")[0] in modules:
                    found.append((node.lineno, ast.unparse(node), f"{node.names[0].name} from {node.module}",
                                  owner.name, node.names[0].asname or node.names[0].name))
            elif not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                stack.extend(ast.iter_child_nodes(node))
    return sorted(found)


def special_reads(tree):
    """(line, what, effect) for each use, by syntax, of a special method that sets or deletes an attribute, or of a
    way to install a trace or profile function.

    Matched: an attribute in SETTERS or TRACERS of any object (`heapq.__setattr__`, `object.__setattr__`,
    `super().__setattr__`, `type(f).__code__.__set__`, `sys.settrace`, `threading.settrace`, `sys.monitoring`), also
    as `getattr(x, "<name>")` with that literal name; and `from sys import` or `from threading import` of a name in
    TRACERS.
    """
    found = []
    for node in ast.walk(tree):
        name = None
        if isinstance(node, ast.Attribute):
            name = node.attr
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
              and len(node.args) > 1 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str)):
            name = node.args[1].value
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module in ("sys", "threading"):
            found += [(node.lineno, ast.unparse(node), TRACING) for alias in node.names if alias.name in TRACERS][:1]
        if name in SETTERS:
            found.append((node.lineno, ast.unparse(node), "sets or deletes an attribute as setattr and delattr do"))
        elif name in TRACERS:
            found.append((node.lineno, ast.unparse(node), TRACING))
    return found


def subset_violations(tree, found):
    """(line, construct, clause of SUBSET_RULE) for each construct of the module outside the subset, in line order.

    calls: every read of a name in SUBSET_CALLS, called (`compile(...)`) or not (`run = exec`, `partial(setattr, x)`),
    whatever the module binds that name to: the match is by name, not by binding, so a read after `from re import
    compile` (a module-level binding syntax cannot show has run) and a read of a parameter named `vars` both count. An
    attribute of that name (`re.compile`, `model.eval`) is not such a read.
    references: the constructs of SUBSET_REFERENCES among `found`, the dynamic access _Scan and namespace_reads match:
    the name `__builtins__`; an attribute named `__builtins__` or `__globals__` of any object, also as getattr with
    that literal name; and `sys.modules`.
    imports: an import statement of importlib or of a submodule of it (`from importlib import resources`).
    """
    outside = [(number, what, SUBSET["references"]) for number, what in found if what in SUBSET_REFERENCES]
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in SUBSET_CALLS:
            outside.append((node.lineno, f"{node.id}()" if id(node) in called else f"the name {node.id}",
                            SUBSET["calls"]))
        elif isinstance(node, ast.Import):
            outside += [(node.lineno, f"import {alias.name}", SUBSET["imports"]) for alias in node.names
                        if alias.name.split(".")[0] == "importlib"]
        elif isinstance(node, ast.ImportFrom) and not node.level and (node.module or "").split(".")[0] == "importlib":
            outside.append((node.lineno, f"from {node.module} import {', '.join(a.name for a in node.names)}",
                            SUBSET["imports"]))
    return sorted(set(outside))


def name_conflicts(module, function, rule, local_top=None, at=str):
    """Why a global name the generated code reads could, in this module, differ from what tq checked; [] if none.

    The guard and the fast path run in the module's namespace, but compile_rewritten
    checks them with the real builtins and modules. So no builtin they read may be bound
    as a module global (by def, class, assignment, del, import, ... at module level, or
    from any scope through a `global` declaration), and every other name they read (the
    guard, heapq, rank helpers) must have exactly one such binding. Also refused, by
    syntax: a module outside SUBSET_RULE (`subset_violations`); star imports; imports of
    or from the builtins module; imports of sys or of a module the generated code uses in
    a class body (`class_body_imports`); special methods that set or delete an attribute,
    and ways to install a trace or profile function (`special_reads`); other dynamic access as _Scan and `namespace_reads`
    match it; and attribute writes through any object of a name the code reads (`x.len`,
    `x.itemgetter`), of any attribute of a name it reads or of a name bound to a module it
    uses (`heapq`, `operator`), of a function's internals, or of a computed name
    (`setattr(x, name, ...)`, `vars(x)`, `x.__dict__`) on an object that starts with a
    name in `namespace_roots` (module-global, imported in any scope, or a builtin's) or
    with no name. Only this module is read; `local_top`, if given, says whether a
    repository module could shadow a standard-library one. `at` formats line numbers.
    """
    reads = generated_reads(module, function, rule)
    modules = GENERATED_MODULES[rule]
    scan = _Scan()
    scan.visit(module)
    roots = namespace_roots(module, scan)
    problems = []
    for name in sorted(reads):
        sites = scan.sites.get(name, [])
        where = ", ".join(at(number) for number in sites)
        if name in vars(builtins):
            if sites:
                problems.append(f"{name} is bound at line {where}, so it would not be the builtin {name}")
        elif len(sites) != 1:
            problems.append(f"{name} needs exactly one binding but has {len(sites)}"
                            + (f" (line {where})" if sites else ""))
    for node in ast.walk(module):
        if isinstance(node, ast.Import):
            problems += [f"line {at(node.lineno)} imports the builtins module, so it can assign to builtins"
                         for alias in node.names if alias.name in BUILTIN_MODULES]
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module in BUILTIN_MODULES:
            problems.append(f"line {at(node.lineno)} imports from the builtins module, which tq refuses like "
                            "importing it")
    dynamic = [(number, what) for number, what, _ in scan.dynamic] + namespace_reads(module, roots)
    outside = subset_violations(module, dynamic)
    problems += [f"{what} at line {at(number)}: a module tq rewrites {clause}" for number, what, clause in outside]
    # A construct both match is reported once, under the subset rule (_Scan's "setattr() with a computed object and
    # name" is the subset's "setattr()" on the same line).
    subset = {(number, what) for number, what, _ in outside}
    problems += [f"{what} at line {at(number)} can bind names at run time" for number, what in dynamic
                 if (number, what.split()[0]) not in subset]
    problems += [f"{what} at line {at(number)} {effect}" for number, what, effect in special_reads(module)]
    # sys and the modules the generated code uses, imported in a class body: the class attribute bound there (C.h after
    # `class C: import heapq as h`) is a name the matches above and below do not follow.
    problems += [f"{statement} at line {at(number)} imports {source} in the body of class {owner}, as the class "
                 f"attribute {owner}.{attribute}, a name this match does not follow"
                 for number, statement, source, owner, attribute in class_body_imports(module, ("sys", *modules))]
    # Writes through a module the generated code uses, under any name an import binds to it, or of an attribute it
    # reads from one, through any object: `op.itemgetter = ...` patches operator for every module. A computed name
    # (attribute None) on an object that may be a module, a builtin or a function reaches a namespace: `vars(sys)`
    # with sys imported in a function, `abs.__self__.__dict__` (the builtins module), `f().__dict__`.
    patched = set().union(*module_names(module, modules).values())
    attributes = {name for names in modules.values() for name in names}
    for number, root, attribute in scan.stores:
        if (root in reads or root in patched or attribute in reads or attribute in attributes
                or attribute in FUNCTION_INTERNALS or (attribute is None and (root is None or root in roots))):
            problems.append(f"the attribute write at line {at(number)} ({root or '<object>'}."
                            f"{attribute or '<computed name>'}) could patch a name or module the generated code reads")
    if local_top:
        problems += [f"a repository module named {top} could shadow the standard-library {top}"
                     for top in modules if local_top(top)]
    return list(dict.fromkeys(problems))   # _Scan and namespace_reads both match `sys.modules`


class _Overlay(SourceView):
    def __init__(self, base, path, raw, sliced=None):
        super().__init__(base.root, base.snapshot, base.commit,
                         sliced=getattr(base, "sliced", False) if sliced is None else sliced)
        self.raw, self.override = dict(base.raw), path
        self.raw[path] = raw

    def read(self, name):
        if name == self.override:
            self.used.add(name)
            return self.raw[name]
        return super().read(name)


def _restricted_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level == 0 and name in {"heapq", "operator"}:
        return importlib.import_module(name)
    raise ImportError(f"Only heapq and operator are importable in the generated code, not {name}")


def compile_rewritten(text, function, template):
    """Execute the rewritten function with its guard and the captured pure rank helpers only.

    No repository import, initializer or other repository code runs; helpers come
    from the extractor's isolated executable source for the fallback body, and only
    the standard-library heapq and operator modules can be imported. The module text
    must pass name_conflicts first: then every builtin the code reads is unbound in the
    module, so the real builtin given here is also what the module itself would use.
    """
    module = ast.parse(text)
    rule = template["rule"]
    conflicts = name_conflicts(module, function, rule)
    if conflicts:
        raise Unsupported(f"{NAMES_REASON}: {'; '.join(conflicts)}")
    captured = ast.parse(template["fallback"].executable_source)
    helpers = [n for n in captured.body if isinstance(n, ast.FunctionDef) and n.name != function]
    kept = helpers + [_function_node(module, guard_name(function, rule)), _function_node(module, function)]
    reads = set().union(*(free_names(node) for node in kept))
    namespace = {"__builtins__": {**{name: vars(builtins)[name] for name in reads if name in vars(builtins)},
                                  "__import__": _restricted_import}}
    if rule == "heap":   # the prefix rule reads no heapq, so a module's own `heapq` name does not matter to it
        namespace[heapq_binding(module) or "heapq"] = importlib.import_module("heapq")
    exec(compile(ast.Module(body=kept, type_ignores=[]), "<tq-optimize>", "exec",
                 flags=__future__.annotations.compiler_flag, dont_inherit=True), namespace)
    return namespace


def outside_domain_inputs(representation):
    post = (lambda s, i: {"score": s, "id": i}) if representation == "mapping" else (lambda s, i: (s, i))
    nan = float("nan")
    big = [post(s, i) for i, s in enumerate(range(HEAP_MIN_N + 8))]
    return [([post(2, 0), post(1, 1)], -1), ([post(2.5, 0), post(1, 1)], 1), ([post(1, 0), post(1, 0)], 1),
            (tuple([post(1, 0), post(2, 1)]), 1), ([post(1, 0), post(2, 1)], True), ([post(1, -1), post(2, 1)], 1),
            ([post(True, 0), post(2, 1)], 2), ([], 0.0),
            # Past the heap rule's size gate: NaN, floats, mixed ID types, negative and non-int k.
            ([post(nan, 0), post(nan, 1)] + big[2:], 3), ([post(0.5, 0)] + big[1:], 3),
            (big[:-1] + [post(7, "x")], 3), (big, -2), (big, 3.0), (big, None)]


def stress_inputs(seed=20261215):
    """Lists past the heap size gate, with heavy score ties, in sorted, reversed and shuffled orders."""
    rnd = random.Random(seed)
    for n in (HEAP_MIN_N, HEAP_MIN_N + 1, 2 * HEAP_MIN_N):
        for spread in (1, 3, n):
            for order in ("shuffled", "sorted", "reversed"):
                values = [(rnd.randint(-spread, spread), i) for i in rnd.sample(range(3 * n), n)]
                if order != "shuffled":
                    values.sort(key=backend.key, reverse=order == "reversed")
                for k in (0, 1, 7, n - 1, n, n + 1):
                    yield values, k


def differential_check(reference, rewritten, guard, representation, workload, rule="prefix"):
    """Rewritten vs original on small inputs, stress inputs, the workload, and inputs outside the domain."""
    adapt = (lambda v: [{"score": s, "id": i} for s, i in v]) if representation == "mapping" else list
    def outcome(function, posts, k):
        try:
            value = function(posts, k)
            return ("value", value, value is posts)
        except Exception as exc:  # the comparison is of behavior, including exceptions
            return ("raised", type(exc).__name__, False)
    counts = {"small_inputs": 0, "stress_inputs": 0, "workload": 0, "outside_domain": 0, "fast_path_taken": 0}
    cases = [("small_inputs", v, k) for v, k in backend.small_inputs(4)]
    cases += [("stress_inputs", v, k) for v, k in stress_inputs()]
    cases += [("workload", [(p["score"], p["id"]) for p in c["posts"]], c["k"]) for c in workload["cases"]]
    for label, values, k in cases:
        posts = adapt(values)
        accepted = guard(posts, k)
        if accepted != expected_guard(rule, values, k):
            raise Unsupported(f"Generated {rule} guard disagrees with its condition on {values[:6]!r}..., k={k}")
        if outcome(rewritten, posts, k) != outcome(reference, posts, k):
            raise Unsupported(f"Rewritten function differs from the original on {values[:6]!r}..., k={k}")
        counts[label] += 1
        counts["fast_path_taken"] += accepted
    for posts, k in outside_domain_inputs(representation):
        if guard(posts, k) or outcome(rewritten, posts, k) != outcome(reference, posts, k):
            raise Unsupported(f"Rewritten function differs from the original outside the domain on "
                              f"{posts[:3]!r}..., k={k!r}")
        counts["outside_domain"] += 1
    return counts


def speed(reference, rewritten, workload, representation, rounds):
    from .verify_change import adapt, time_functions
    totals = {"reference": 0.0, "rewritten": 0.0}
    for case in workload["cases"]:
        posts = adapt([(p["score"], p["id"]) for p in case["posts"]], representation)
        measured = time_functions({"reference": reference, "rewritten": rewritten}, posts, case["k"], rounds)
        for name in totals:
            totals[name] += min(measured["ns_per_call"][name])
    return {"workload_ns_reference": round(totals["reference"]), "workload_ns_rewritten": round(totals["rewritten"]),
            "speedup": totals["reference"] / totals["rewritten"] if totals["rewritten"] else None,
            "role": "Wall-clock is separate evidence; no proof here is about wall-clock time"}


def choose(candidates, allow_slower):
    """The measured-fastest checked candidate; None unless it beats the original (or allow_slower)."""
    checked = [c for c in candidates if c.get("status") == "checked"]
    if not checked:
        return None
    best = max(checked, key=lambda c: c["speed"]["speedup"] or 0)
    return best if allow_slower or (best["speed"]["speedup"] or 0) > 1 else None


def tracked_paths(root):
    """Paths in the Git index: tracked files, including newly added ones."""
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "-z"], capture_output=True,
                            check=True).stdout
    return {os.fsdecode(name) for name in listed.split(b"\0") if name}


def tracked_part(snapshot, tracked):
    """The snapshot restricted to tracked paths: what --apply carries over and commits."""
    return _tree({p: h for p, h in snapshot.files.items() if p in tracked},
                 {p: r for p, r in snapshot.unknown.items() if p in tracked})


def remove_worktree(root, worktree, branch):
    """Undo `git worktree add -b branch worktree`: remove the worktree, then the branch, whichever exists.

    The caller checked that neither existed before, so both are this run's own.
    """
    def branch_exists():
        return git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False).returncode == 0
    steps = []
    if worktree.exists():
        steps.append(git(root, "worktree", "remove", "--force", str(worktree), check=False))
    if branch_exists():
        steps.append(git(root, "branch", "-D", branch, check=False))
    return {"worktree": str(worktree), "worktree_removed": not worktree.exists(), "branch": branch,
            "branch_deleted": not branch_exists(), "errors": [p.stderr.strip() for p in steps if p.returncode]}


def carry_over(source_root, source_snapshot, head_snapshot, destination):
    """Make the new worktree byte-identical (in the snapshot's scope) to the observed one."""
    changes = compare(head_snapshot, source_snapshot)
    for path in changes["deleted"]:
        (destination / path).unlink()
    for path in changes["added"] + changes["modified"]:
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink() or target.exists():
            target.unlink()
        source = source_root / path
        if source.is_symlink():
            target.symlink_to(source.readlink())
        else:
            shutil.copy2(source, target)
    return changes


def commit(root, message, paths=None):
    git(root, "add", "-A", "--", *(paths or ["."]))
    identity = []
    if git(root, "config", "user.email", check=False).returncode:
        identity = ["-c", "user.name=tq optimize", "-c", "user.email=tq-optimize@localhost"]
    git(root, *identity, "commit", "-q", "--no-verify", "-F", "-", input=message)
    return git(root, "rev-parse", "HEAD").stdout.strip()


def line_map(old_text, new_text):
    """Map each unchanged line of old_text to its 1-based line in new_text."""
    matcher = difflib.SequenceMatcher(a=old_text.splitlines(), b=new_text.splitlines(), autojunk=False)
    return {block.a + i + 1: block.b + i + 1 for block in matcher.get_matching_blocks() for i in range(block.size)}


def located_assumptions(before, template, fast_line, path, old_text, new_text):
    """Assumptions with lines in the real files.

    Recognition lowers regenerated source, whose line numbers do not match the file,
    so import-time assumptions come from extracting the original (identical outside
    the rewritten function, apart from an added standard-library import, which sliced
    mode trusts), moved to their lines in the rewritten file, and each library
    contract is placed on the fast path's actual line. Lines refer to the rewritten file.
    """
    located, seen = [], set()
    contracts = [dict(a, line=fast_line, path=path) for a in template["assumptions"] if a.get("kind") == "library_contract"]
    moved = line_map(old_text, new_text)
    shifted = [dict(a, line=moved.get(a.get("line"), a.get("line"))) if a.get("path") == path else a
               for a in before.assumptions]
    for item in [*contracts, *shifted]:
        identity = (item.get("kind"), item.get("path"), item.get("line"), item.get("statement"), item.get("call"))
        if identity not in seen:
            seen.add(identity)
            located.append(item)
    return located


def build_candidate(rule, args, view, path, before, original, workload, output, observed):
    """Rewrite, recognize, and check one rule; measure it only if every check passed."""
    candidate = {"rule": rule, "status": "unknown"}
    try:
        text = rewrite_module(original, args.function, before.arguments, before.representation, rule)
        template = recognize(_Overlay(view, path, text.encode()), path, args.function)
        if not template or template["rule"] != rule:
            candidate["reason"] = "Rewritten source does not match its own template; refusing to apply"
            return candidate
        # Before any proof or test: they run in an isolated namespace, the module would not.
        back = {new: old for old, new in line_map(original, text).items()}
        conflicts = name_conflicts(ast.parse(text), args.function, rule, view.local_top,
                                   lambda n: str(back[n]) if n in back else f"{n} of the rewritten file")
        if conflicts:
            candidate.update(name_conflicts=conflicts, reason=f"{NAMES_REASON}: {'; '.join(conflicts)}")
            return candidate
        if rule == "prefix":
            lean = find_lean(args.lean)
            if not lean:
                candidate["reason"] = "No Lean checker found (pass --lean or set PATH); the prefix rule needs a checked proof"
                return candidate
            if not before.cost_faithful:
                candidate["reason"] = "Reference value IR omits executed work; no cost certificate"
                return candidate
            directory = output / "proof"
            directory.mkdir(exist_ok=True)
            optimum = certify_optimum(before, before, observed.root, directory, lean, workload,
                                      before.representation, args.rounds)
            candidate["optimality"] = optimum
            if optimum["status"] != "proven_in_cost_model":
                candidate["reason"] = optimum.get("reason", "Optimality proof was not checked")
                return candidate
            candidate["artifact_hashes"] = {p.relative_to(output).as_posix(): backend.sha256(p)
                                            for p in directory.rglob("*") if p.is_file()}
            candidate["claim"] = (f"equal to the original body under condition B ({CONDITION_NAMES}), minimum "
                                  f"operation count min(k, n) in cost model {optimum['cost_model']['name']} (Lean)")
        else:
            candidate["optimality"] = {"status": "not_claimed",
                                       "reason": "The Lean cost model has no heap operation; no lower bound is proved"}
            candidate["claim"] = ("equal to the original body by the heapq.nsmallest contract (sliced lowering to the "
                                  "same IR, checked on every small input) when scores and IDs are plain ints; "
                                  "no Lean proof")
        namespace = compile_rewritten(text, args.function, template)
        candidate["validation"] = differential_check(before.function, namespace[args.function],
                                                     namespace[guard_name(args.function, rule)],
                                                     before.representation, workload, rule)
        candidate["speed"] = speed(before.function, namespace[args.function], workload, before.representation,
                                   args.rounds)
        rewritten_node = _function_node(ast.parse(text), args.function)
        guarded = rewritten_node.body[_docstring_count(rewritten_node)]
        candidate["assumptions"] = located_assumptions(before, template, guarded.body[0].lineno, path,
                                                       original, text)
        candidate["rewrite"] = {"fast_path": ast.unparse(guarded.body[0].value),
                                "guard": guard_name(args.function, rule), "guard_ast_sha256": template["guard_ast_sha256"],
                                "rewritten_file_sha256": hashlib.sha256(text.encode()).hexdigest()}
        # Every file the checks read; --apply commits tracked files only, so these must be tracked.
        candidate["inputs_read"] = sorted({*before.dependencies, *template["fallback"].dependencies,
                                           *template["fast"].dependencies})
        candidate.update(status="checked", text=text)
    except (Unsupported, SyntaxError) as exc:
        candidate["reason"] = str(exc)
    return candidate


def optimize(args):
    root = Path(git(args.worktree or Path.cwd(), "rev-parse", "--show-toplevel").stdout.strip()).resolve()
    path = PurePosixPath(args.file).as_posix()
    output = args.output.resolve()
    exclusions = (".pytest_cache",)
    if output.is_relative_to(root):
        relative = output.relative_to(root).as_posix()
        if git(root, "ls-files", "--", relative).stdout:
            raise ValueError("Output directory overlaps tracked inputs")
        exclusions += (relative,)
    observed = snapshot_worktree(root, exclusions)
    view = SourceView(root, observed, sliced=args.sliced)
    report = {"schema": SCHEMA, "status": "unknown", "worktree": str(root), "file": path, "function": args.function,
              "mode": "sliced" if args.sliced else "strict", "observed_root": observed.root,
              "trust_assumptions": TRUST + APPLY_TRUST, "whole_application_verified": False}
    output.mkdir(parents=True, exist_ok=True)

    def finish(code):
        (output / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
        print(json.dumps({k: report.get(k) for k in ["status", "reason", "rule", "basis", "speed", "candidates_summary",
                                                     "applied", "removed", "fixed_point", "report"]
                          if report.get(k) is not None}, indent=2, default=str))
        return code

    report["report"] = str(output / "report.json")
    # Unknown inputs elsewhere (symlink targets, submodules) do not block the run: the
    # extractor refuses to read any of them, so they cannot be a dependency of the checks.
    report["unknown_inputs_outside_dependencies"] = len(observed.unknown)
    if path in observed.unknown:
        report["reason"] = f"{path} is outside the known file scope: {observed.unknown[path]}"
        return finish(2)
    existing = recognize(view, path, args.function)
    if existing:
        conflicts = name_conflicts(view.module(path), args.function, existing["rule"], view.local_top)
        if conflicts:
            report.update(status="unknown", rule=existing["rule"], name_conflicts=conflicts,
                          reason=f"Function is a tq-guarded rewrite ({existing['rule']} rule), but its module fails "
                                 f"the name check: {'; '.join(conflicts)}")
            return finish(2)
        report.update(status="already_optimized", fixed_point=True, rule=existing["rule"],
                      reason=f"Function is already a tq-guarded rewrite ({existing['rule']} rule); nothing to rewrite")
        return finish(0)
    try:
        before = extract(view, path, args.function)
    except Unsupported as exc:
        report["reason"] = f"Outside the supported subset ({report['mode']} mode): {exc}"
        return finish(2)
    report["reference"] = before.manifest()
    if before.expression != REFERENCE:
        report.update(status="no_rule", reason=f"No rewrite rule for {before.expression.display()}")
        return finish(2)
    workload = backend.validate_workload(json.loads(args.workload.read_text()) if args.workload
                                         else backend.generated_workload())
    original = view.read(path).decode()
    rules = RULES if args.rule == "auto" else (args.rule,)
    candidates = [build_candidate(rule, args, view, path, before, original, workload, output, observed)
                  for rule in rules]
    report["candidates"] = [{k: v for k, v in c.items() if k != "text"} for c in candidates]
    report["candidates_summary"] = {c["rule"]: (f"checked, {c['speed']['speedup']:.2f}x" if c["status"] == "checked"
                                                else f"{c['status']}: {c.get('reason')}") for c in candidates}
    selected = choose(candidates, args.allow_slower)
    if selected is None:
        checked = [c for c in candidates if c["status"] == "checked"]
        report.update(status="checked_not_applied" if checked else "unknown",
                      reason=("No checked rewrite was faster than the original on this workload (--allow-slower "
                              "overrides)") if checked else "No rule produced a checked rewrite")
        return finish(2)
    text, rule = selected["text"], selected["rule"]
    report.update(rule=rule, basis=BASIS[rule], speed=selected["speed"], rewrite=selected["rewrite"],
                  claim=selected["claim"], optimality=selected["optimality"],
                  assumptions=selected["assumptions"], validation=selected["validation"],
                  inputs_read=selected["inputs_read"])
    # Recognizing the heap rule's fast path always uses sliced extraction.
    report["trust_assumptions"] = (TRUST + (TRUST_SLICED if args.sliced or rule == "heap" else []) + APPLY_TRUST
                                   + ([HEAP_TRUST] if rule == "heap" else []))
    diff = "".join(difflib.unified_diff(original.splitlines(keepends=True), text.splitlines(keepends=True),
                                        f"a/{path}", f"b/{path}"))
    (output / "optimize.patch").write_text(diff)
    report["patch"] = str(output / "optimize.patch")
    report["status"] = "checked"
    report["artifact_hashes"] = selected.get("artifact_hashes", {})
    report["toolkit_hashes"] = {**toolkit_hashes(), "optimize.py": backend.sha256(Path(__file__))}
    if not (args.apply or args.in_place):
        return finish(0)

    # The snapshot must still describe the worktree we are about to copy or edit.
    if snapshot_worktree(root, exclusions).root != observed.root:
        report.update(status="unknown", reason="Worktree changed during analysis; nothing applied")
        return finish(2)
    summary = (f"Checked for {path}:{args.function} ({rule} rule): {selected['claim']}; "
               f"original body is the fallback everywhere else. Measured {selected['speed']['speedup']:.2f}x "
               f"the original's speed on the workload.")

    def settle(target_root, target_view):
        """Fixed point: a second pass over the applied tree must recognize its own output and pass the name check."""
        report["fixed_point"] = False   # true only once both checks below pass
        again = recognize(target_view, path, args.function)
        if not again:
            report.update(status="unknown", reason="Applied source is not recognized on a second pass")
            return 2
        conflicts = name_conflicts(target_view.module(path), args.function, rule, target_view.local_top)
        if conflicts:
            report.update(status="unknown", name_conflicts=conflicts,
                          reason=f"Applied source fails the name check: {'; '.join(conflicts)}")
            return 2
        report.update(status="applied", fixed_point=True)
        record = {key: report[key] for key in ["schema", "file", "function", "mode", "rule", "basis", "observed_root",
                                               "rewrite", "claim", "assumptions", "artifact_hashes", "toolkit_hashes",
                                               "applied", "trust_assumptions"]}
        if rule == "prefix":
            record["optimality_scope"] = selected["optimality"]["guard_scope"]
        # Per-function freshness: `tq scope --check-certificate` re-hashes this slice, the import-time code of its
        # files, and every other file the extractor read (a file the slice misses still counts).
        from .scope import Index
        applied_tree = snapshot_worktree(target_root, exclusions)
        index = Index(target_root, list(applied_tree.files))
        read = {*report["reference"]["dependencies"], *again["fallback"].dependencies, *again["fast"].dependencies}
        record["slice"] = index.certificate_slice(f"{path}::{args.function}", sorted(read))
        record["exclusions"] = list(exclusions)
        report["slice_hash"] = record["slice"]["hash"]
        (output / RECORD[rule]).write_text(json.dumps(record, indent=2, default=str) + "\n")
        report["certificate" if rule == "prefix" else "check_record"] = str(output / RECORD[rule])
        return 0

    if args.in_place:
        (root / path).write_bytes(text.encode())
        applied_root = snapshot_worktree(root, exclusions)
        report["applied"] = {"mode": "in_place", "worktree": str(root), "root": applied_root.root,
                             "changes": compare(observed, applied_root)}
        return finish(settle(root, SourceView(root, applied_root, sliced=args.sliced)))

    head = git(root, "rev-parse", "HEAD").stdout.strip()
    tag = observed.root[:8]
    branch = args.branch or f"tq/optimize-{args.function}-{tag}"
    target_root = (args.into or root.parent / f"{root.name}-tq-{args.function}-{tag}").resolve()
    if target_root.exists():
        report.update(status="unknown", reason=f"Worktree path already exists: {target_root}; pass --into")
        return finish(2)
    if git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False).returncode == 0:
        report.update(status="unknown", reason=f"Branch {branch} already exists; pass --branch")
        return finish(2)
    # Only tracked files (the index, newly added files included) are carried over and committed: an
    # untracked .env or scratch file must not land on a branch that may be pushed.
    tracked = tracked_paths(root)
    untracked = sorted(p for p in {*observed.files, *observed.unknown} if p not in tracked)
    read = sorted(set(untracked) & set(selected["inputs_read"]))
    if read:
        report.update(status="unknown", untracked_inputs=read,
                      reason=(f"The checks read untracked files, which --apply does not commit: {', '.join(read)}. "
                              "Add them with git add, or use --in-place"))
        return finish(2)
    baseline = tracked_part(observed, tracked)

    def into_worktree():
        carried = carry_over(root, baseline, snapshot_commit(root, head, exclusions), target_root)
        reproduced = snapshot_worktree(target_root, exclusions)
        if reproduced.root != baseline.root:
            report.update(status="unknown", reason="New worktree did not reproduce the observed tracked files; "
                                                   "nothing committed")
            return 2
        base_commit = head
        if any(carried.values()):
            base_commit = commit(target_root, f"tq: carry over uncommitted changes to tracked files\n\n"
                                              f"TQ-Baseline-Root: {baseline.root}\n")
        (target_root / path).write_bytes(text.encode())
        applied_root = snapshot_worktree(target_root, exclusions)
        changes = compare(reproduced, applied_root)
        if changes != {"added": [], "deleted": [], "modified": [path]}:
            report.update(status="unknown", reason=f"Unexpected changes in the new worktree: {changes}")
            return 2
        trailers = [f"TQ-Rule: {rule}", f"TQ-Basis: {BASIS[rule]}", f"TQ-Baseline-Root: {baseline.root}",
                    f"TQ-Candidate-Root: {applied_root.root}"]
        if rule == "prefix":   # the heap rule has no proof artifacts to hash
            digest = hashlib.sha256(json.dumps(report["artifact_hashes"], sort_keys=True).encode()).hexdigest()
            trailers.append(f"TQ-Proof-Artifacts-SHA256: {digest}")
        message = f"tq optimize: {rule} rewrite for {args.function}\n\n{summary}\n\n" + "\n".join(trailers) + "\n"
        applied_commit = commit(target_root, message, [path])
        report["applied"] = {"mode": "worktree", "worktree": str(target_root), "branch": branch,
                             "base_commit": base_commit, "commit": applied_commit, "carried_over_uncommitted": carried,
                             "untracked_not_carried_over": untracked, "baseline_root": baseline.root,
                             "root": applied_root.root}
        return settle(target_root, SourceView(target_root, applied_root, sliced=args.sliced))

    try:
        git(root, "worktree", "add", "-q", "-b", branch, str(target_root), head)
        code = into_worktree()
    except BaseException as exc:
        report.update(status="unknown", reason=f"--apply failed: {type(exc).__name__}: {exc}",
                      removed=remove_worktree(root, target_root, branch))
        (output / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
        raise
    if code:   # nothing half-done stays behind: a rerun must not find this path or branch
        report["removed"] = remove_worktree(root, target_root, branch)
    return finish(code)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq optimize", description=__doc__.split("\n\n")[0])
    parser.add_argument("--file", required=True, help="Repository-relative Python file")
    parser.add_argument("--function", required=True)
    parser.add_argument("--worktree", type=Path, help="Checkout to read (default: current directory)")
    parser.add_argument("--output", type=Path, default=Path("data/cache/optimize/latest"))
    parser.add_argument("--workload", type=Path)
    parser.add_argument("--lean")
    parser.add_argument("--rounds", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--rule", choices=("auto", *RULES), default="auto",
                        help="auto: check every rule and pick the measured-fastest (default)")
    parser.add_argument("--sliced", action="store_true",
                        help="Sliced extraction: accept modules with import-time code, listed as assumptions")
    parser.add_argument("--allow-slower", action="store_true",
                        help="Apply the fastest checked rewrite even if it is not faster than the original")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true",
                      help="Commit the checked rewrite on a new branch in a new git worktree; uncommitted changes to "
                           "tracked files are carried over, untracked files are not")
    mode.add_argument("--in-place", action="store_true",
                      help="Write the checked rewrite into this checkout, uncommitted")
    parser.add_argument("--branch", help="Branch for --apply (default tq/optimize-<function>-<root>)")
    parser.add_argument("--into", type=Path, help="Path for the new worktree (default: sibling of the checkout)")
    args = parser.parse_args(argv)
    try:
        return optimize(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        detail = getattr(exc, "stderr", "") or ""
        print(f"tq optimize: {exc} {detail}".strip(), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
