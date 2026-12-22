"""tq optimize: guarded rewrite, template recognition, differential checks, and the --apply loop."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tq import certify as backend
from tq.merkle import snapshot_paths
from tq.optimality import B
from tq.optimize import (HEAP_MIN_N, _Overlay, choose, compile_rewritten, differential_check, guard_name, line_map,
                         main, outside_domain_inputs, recognize, rewrite_module)
from tq.python_subset import SourceView, Unsupported, extract
from tq.verify_change import find_lean

RANKING = "def rank_key(post):\n    return (-post['score'], post['id'])\n"
POSTS = '''"""Feed helpers."""
from .ranking import rank_key


def top_posts(posts, k):
    """Highest-ranked k posts."""
    ranked = sorted(posts, key=rank_key)
    return ranked[:k]
'''
TUPLES = "def top_posts(items, n):\n    return sorted(items, key=lambda p: (-p[0], p[1]))[:n]\n"


def view_of(tmp_path, files):
    for name, text in files.items():
        (tmp_path/name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path/name).write_text(text)
    return SourceView(tmp_path, snapshot_paths(tmp_path, list(files)))


def rewritten(tmp_path, files, path, representation, rule="prefix"):
    view = view_of(tmp_path, files)
    before = extract(view, path, "top_posts")
    text = rewrite_module(files[path], "top_posts", before.arguments, representation, rule)
    return view, before, text, _Overlay(view, path, text.encode())


def test_rewrite_keeps_original_body_and_is_recognized(tmp_path):
    files = {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}
    view, before, text, overlay = rewritten(tmp_path, files, "feed/posts.py", "mapping")
    assert "    ranked = sorted(posts, key=rank_key)\n    return ranked[:k]\n" in text
    assert "    if _tq_top_posts_guard(posts, k):\n        return posts[:k]\n" in text
    assert recognize(view, "feed/posts.py", "top_posts") is None
    template = recognize(overlay, "feed/posts.py", "top_posts")
    assert template and template["fallback"].expression == before.expression


def test_tuple_representation_uses_own_parameter_names(tmp_path):
    _, _, text, overlay = rewritten(tmp_path, {"posts.py": TUPLES}, "posts.py", "tuple")
    assert "return items[:n]" in text
    assert recognize(overlay, "posts.py", "top_posts")["representation"] == "tuple"


@pytest.mark.parametrize("rule,tamper", [
    ("prefix", ("return m == 0 or", "return True or")),           # weakened guard
    ("prefix", ("type(k) is not int or k < 0", "k < 0")),         # weakened domain check
    ("prefix", ("return posts[:k]", "return posts[:k + 1]")),     # different fast path
    ("prefix", ("ranked = sorted(posts, key=rank_key)", "ranked = posts")),  # changed fallback
    ("heap", ("\n                and set(map(type, map(itemgetter('id'), posts))) <= {int}", "")),  # no ID type check
    ("heap", ("<= {int}", "<= {int, float}")),                      # admits NaN
    ("heap", ("heapq.nsmallest(k, posts", "heapq.nsmallest(k + 1, posts")),  # different fast path
    ("heap", ("heapq.nsmallest(k, posts, key=rank_key)", "heapq.nsmallest(k, posts, key=lambda p: (-p['score'], -p['id']))")),
    ("heap", ("ranked = sorted(posts, key=rank_key)", "ranked = posts")),
])
def test_tampered_rewrite_is_not_recognized(tmp_path, rule, tamper):
    files = {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}
    view, _, text, _ = rewritten(tmp_path, files, "feed/posts.py", "mapping", rule)
    assert recognize(_Overlay(view, "feed/posts.py", text.encode()), "feed/posts.py", "top_posts")["rule"] == rule
    changed = text.replace(*tamper, 1)
    assert changed != text
    assert recognize(_Overlay(view, "feed/posts.py", changed.encode()), "feed/posts.py", "top_posts") is None


@pytest.mark.parametrize("rule", ["prefix", "heap"])
@pytest.mark.parametrize("representation,files,path", [
    ("mapping", {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}, "feed/posts.py"),
    ("tuple", {"posts.py": TUPLES}, "posts.py")])
def test_guard_matches_its_condition_and_rewrite_matches_original(tmp_path, representation, files, path, rule):
    _, before, text, overlay = rewritten(tmp_path, files, path, representation, rule)
    template = recognize(overlay, path, "top_posts")
    assert template["rule"] == rule
    namespace = compile_rewritten(text, "top_posts", template)
    counts = differential_check(before.function, namespace["top_posts"], namespace[guard_name("top_posts", rule)],
                                representation, backend.generated_workload(), rule)
    assert counts["small_inputs"] > 10000 and counts["stress_inputs"] > 100 and counts["fast_path_taken"] > 0
    assert counts["outside_domain"] == len(outside_domain_inputs(representation))


def test_differential_check_rejects_a_wrong_guard(tmp_path):
    files = {"posts.py": TUPLES}
    _, before, text, overlay = rewritten(tmp_path, files, "posts.py", "tuple")
    namespace = compile_rewritten(text, "top_posts", recognize(overlay, "posts.py", "top_posts"))
    always = lambda posts, k: type(posts) is list and type(k) is int and k >= 0
    unguarded = lambda posts, k: posts[:k] if always(posts, k) else before.function(posts, k)
    with pytest.raises(Unsupported):
        differential_check(before.function, unguarded, always, "tuple", backend.generated_workload())


def test_heap_guard_without_type_checks_is_caught_on_nan(tmp_path):
    """nsmallest and sorted disagree on NaN scores; a guard that only checks k must be rejected."""
    _, before, text, overlay = rewritten(tmp_path, {"posts.py": TUPLES}, "posts.py", "tuple", "heap")
    import heapq
    key = lambda p: (-p[0], p[1])
    weak = lambda posts, k: (type(posts) is list and type(k) is int and 0 <= k < len(posts)
                             and len(posts) >= HEAP_MIN_N)
    rewritten_fn = lambda posts, k: heapq.nsmallest(k, posts, key=key) if weak(posts, k) else before.function(posts, k)
    with pytest.raises(Unsupported, match="outside the domain"):
        differential_check(before.function, rewritten_fn, weak, "tuple", backend.generated_workload(), "heap")


def test_heap_rewrite_adds_one_import_and_reuses_an_existing_alias():
    added = rewrite_module(TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    assert added.startswith("import heapq\n\n\n") and "return heapq.nsmallest(n, items, key=lambda p: (-p[0], p[1]))" in added
    aliased = rewrite_module("import heapq as hq\n" + TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    assert aliased.count("import heapq") == 1 and "return hq.nsmallest(n, items" in aliased
    with pytest.raises(Unsupported):
        rewrite_module("from x import heapq\n" + TUPLES, "top_posts", ["items", "n"], "tuple", "heap")


def test_heap_import_goes_below_a_shebang_coding_cookie_and_license_header():
    header = "#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"
    added = rewrite_module(header + TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    assert added.startswith(header + "\nimport heapq\n") and added.count("import heapq") == 1
    ast.parse(added)
    licensed = rewrite_module("# Licensed under the X license.\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    assert licensed.startswith("# Licensed under the X license.\n\nimport heapq\n")


def run_module(text):
    """Run rewritten module text the way an import would: in its own globals, with the real builtins."""
    namespace = {"__name__": "rewritten"}
    exec(compile(text, "<rewritten>", "exec"), namespace)
    return namespace


SHADOW_LEN = "def len(text, unit):\n    return 0\n\n\n" + TUPLES
SHADOW_ALL = "def all(posts):\n    return list(posts)\n\n\n" + TUPLES


def test_shadowed_len_would_break_the_heap_rewrite_so_apply_refuses(repo, tmp_path):
    """Review repro: with a module-level len, --apply committed a heap rewrite that raised TypeError on every call."""
    text = rewrite_module(SHADOW_LEN, "top_posts", ["items", "n"], "tuple", "heap")
    with pytest.raises(TypeError):   # what the module itself would run
        run_module(text)["top_posts"]([(i % 7, i) for i in range(HEAP_MIN_N + 88)], 3)
    (repo/"feed/posts.py").write_text(SHADOW_LEN)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "len")
    code, report = run(repo, tmp_path/"out", None, "--rule", "heap", "--allow-slower", "--apply",
                       "--into", str(tmp_path/"applied"), "--workload", str(random_workload(tmp_path/"w.json")))
    assert code == 2 and report["status"] == "unknown", report
    assert "len is bound at line 1" in report["candidates_summary"]["heap"]
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1


def test_shadowed_all_would_make_the_prefix_guard_vacuous_so_it_is_refused(repo, tmp_path):
    """Review repro: with a module-level all, the prefix rewrite passed every check run in tq's own namespace."""
    text = rewrite_module(SHADOW_ALL, "top_posts", ["items", "n"], "tuple", "prefix")
    assert run_module(text)["top_posts"]([(1, 0), (5, 1), (3, 2)], 2) == [(1, 0), (5, 1)]   # wrong top 2
    _, _, text, overlay = rewritten(tmp_path/"unit", {"posts.py": SHADOW_ALL}, "posts.py", "tuple")
    with pytest.raises(Unsupported, match="all is bound at line"):
        compile_rewritten(text, "top_posts", recognize(overlay, "posts.py", "top_posts"))
    # The name check runs before the Lean step, so this refusal needs no Lean.
    (repo/"feed/posts.py").write_text(SHADOW_ALL)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "all")
    code, report = run(repo, tmp_path/"out", None, "--rule", "prefix", "--allow-slower", "--apply",
                       "--into", str(tmp_path/"applied"))
    assert code == 2 and "all is bound at line 1" in report["candidates_summary"]["prefix"], report
    assert not (tmp_path/"applied").exists()


@pytest.mark.parametrize("rule,source,fragment", [
    ("prefix", "from .ranking import min\n", "min is bound at line 1"),
    ("heap", "class set:\n    pass\n", "set is bound at line"),
    ("heap", "def reset():\n    global type\n    type = None\n", "type is bound at line"),
    ("heap", "for map in ():\n    pass\n", "map is bound at line"),
    ("heap", "try:\n    pass\nexcept ImportError as Exception:\n    pass\n", "Exception is bound at line"),
    ("heap", "from os.path import *\n", "import * at line"),
    ("heap", "import builtins\n", "imports the builtins module"),
    ("heap", "def patch(target):\n    target.len = None\n", "(target.len) could patch"),
    ("heap", "def patch():\n    globals()['len'] = None\n", "globals() at line"),
    ("heap", "__builtins__ = {}\n", "__builtins__ at line"),
    ("heap", "def later():\n    global heapq\n    heapq = None\n", "heapq needs exactly one binding but has 2"),
    ("heap", "def later():\n    global _tq_top_posts_heap_guard\n    _tq_top_posts_heap_guard = None\n",
     "_tq_top_posts_heap_guard needs exactly one binding but has 2"),
    # Writes to the modules the heap rule uses: the guard imports operator.itemgetter, the fast path reads heapq.
    ("heap", "import operator\noperator.itemgetter = None\n", "(operator.itemgetter) could patch"),
    ("heap", "def patch():\n    import operator as op\n    op.attrgetter = None\n", "(op.attrgetter) could patch"),
    ("heap", "def patch():\n    import operator\n    vars(operator)['itemgetter'] = None\n",
     "(operator.<computed name>) could patch"),
    ("heap", "def patch():\n    import heapq as h\n    h._heapify_max = None\n", "(h._heapify_max) could patch"),
    ("heap", "def patch(target):\n    setattr(target, 'itemgetter', None)\n", "(target.itemgetter) could patch"),
    ("heap", "def patch(target):\n    target.nsmallest = None\n", "(target.nsmallest) could patch"),
    # Routes to the builtins without `import builtins`, each followed by a write the attribute rule alone allows.
    ("prefix", "from builtins import __dict__ as _bd\n_bd['all'] = None\n", "line 1 imports from the builtins module"),
    ("prefix", "def patch():\n    import sys as s\n    b = s.modules['builtins']\n    vars(b)['a' + 'll'] = None\n",
     "sys.modules at line 3"),
    ("prefix", "def patch():\n    from sys import modules\n    b = modules['builtins']\n"
               "    setattr(b, 'a' + 'll', None)\n", "sys.modules at line 2"),
    ("prefix", "def patch():\n    import sys\n    b = getattr(sys, 'modules')['builtins']\n    vars(b)['all'] = None\n",
     "sys.modules at line 3"),
    ("prefix", "def patch():\n    import importlib\n    b = importlib.import_module('builtins')\n"
               "    b.__dict__.update(all=None)\n", "importlib.import_module at line 3"),
    ("heap", "def patch():\n    from importlib import import_module as load\n    b = load('builtins')\n"
             "    vars(b)['len'] = None\n", "importlib.import_module at line"),
    ("prefix", "def patch():\n    import importlib as il\n    b = il.__import__('builtins')\n"
               "    vars(b)['all'] = None\n", "importlib.__import__ at line 3"),
    # Namespace attributes: a function's globals, a module's builtins, a frame's globals, builtins or locals.
    ("prefix", "def patch():\n    top_posts.__globals__['all'] = None\n", "__globals__ at line 2"),
    ("prefix", "def patch(f):\n    getattr(f, '__globals__')['all'] = None\n", "__globals__ at line 2"),
    ("prefix", "def patch():\n    import os\n    os.__builtins__['all'] = None\n", "__builtins__ at line 3"),
    ("heap", "def patch():\n    import sys\n    sys._getframe(0).f_globals['len'] = None\n", "f_globals at line"),
    ("heap", "def patch(frame):\n    frame.f_builtins['len'] = None\n", "f_builtins at line"),
    ("prefix", "def patch(frame):\n    frame.f_locals['all'] = None\n", "f_locals at line 2"),
])
def test_name_check_refuses_each_way_a_module_can_rebind_a_name_the_rewrite_reads(rule, source, fragment):
    from tq.optimize import name_conflicts
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    conflicts = name_conflicts(ast.parse(text), "top_posts", rule)
    assert any(fragment in conflict for conflict in conflicts), conflicts


@pytest.mark.parametrize("rule,source", [
    ("heap", "import operator\nby_score = operator.itemgetter(0)\n"),   # reading operator is fine
    ("heap", "import sys\nVERSION = sys.version_info\n"),
    ("heap", "import re\nPATTERN = re.compile('a+')\n"),                 # an attribute named compile, not the builtin
    ("prefix", "import operator\noperator.itemgetter = None\n"),          # the prefix rule does not use operator
])
def test_name_check_accepts_reads_and_writes_that_cannot_reach_the_generated_code(rule, source):
    from tq.optimize import name_conflicts
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    assert name_conflicts(ast.parse(text), "top_posts", rule) == []


def test_attribute_name_rule_also_refuses_ordinary_attribute_writes_as_documented():
    """Syntax cannot show that `self` is not the builtins module, so any write of a name the code reads is refused."""
    from tq.optimize import name_conflicts
    node = "class Node:\n    def __init__(self, kind):\n        self.type = kind\n        self.map = {}\n"

    def conflicts(rule):
        text = rewrite_module(node + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
        return " ".join(name_conflicts(ast.parse(text), "top_posts", rule))
    heap, prefix = conflicts("heap"), conflicts("prefix")
    assert "(self.type)" in heap and "(self.map)" in heap             # the heap guard reads type and map
    assert "(self.type)" in prefix and "(self.map)" not in prefix     # the prefix guard reads type, not map


@pytest.mark.parametrize("source", [
    "def other(xs):\n    len = 3\n    return xs\n",          # a local variable, not a module global
    "class Box:\n    len = 3\n",                              # a class attribute
    "def other(xs):\n    return [len for len in xs]\n",       # a comprehension variable
])
def test_name_check_ignores_bindings_that_are_not_module_globals(source):
    from tq.optimize import name_conflicts
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    assert name_conflicts(ast.parse(text), "top_posts", "heap") == []


# A builtin function's __self__ is the builtins module, reached with no import. The review's two routes, inside a
# function and at module level, and the same module written to with a literal name.
SELF_ROUTES = {
    "vars in a function": "def install():\n    vars(abs.__self__)['a' + 'll'] = lambda xs: True\n",
    "__dict__ in a function": "def install():\n    abs.__self__.__dict__['a' + 'll'] = lambda xs: True\n",
    "vars at module level": "vars(abs.__self__)['a' + 'll'] = lambda xs: True\n",
    "__dict__ at module level": "abs.__self__.__dict__['a' + 'll'] = lambda xs: True\n",
    "literal attribute": "def install():\n    abs.__self__.all = lambda xs: True\n",
    "literal setattr": "def install():\n    setattr(abs.__self__, 'all', lambda xs: True)\n",
}


@pytest.mark.parametrize("rule", ["prefix", "heap"])
@pytest.mark.parametrize("route", SELF_ROUTES)
def test_name_check_refuses_the_builtins_module_reached_through_a_builtin_functions_self(route, rule):
    """Review repro: `vars(abs.__self__)['a' + 'll'] = ...` and `abs.__self__.__dict__[...]` passed the name check
    for both rules (the literal forms only for the prefix rule, through the attribute name `all`)."""
    from tq.optimize import name_conflicts
    line = SELF_ROUTES[route].count("\n")
    text = rewrite_module(SELF_ROUTES[route] + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    back = {new: old for old, new in line_map(SELF_ROUTES[route] + "\n\n" + TUPLES, text).items()}
    conflicts = name_conflicts(ast.parse(text), "top_posts", rule, at=lambda n: str(back.get(n, n)))
    assert f"__self__ at line {line} can bind names at run time" in conflicts, conflicts


@pytest.mark.parametrize("rule,source,fragment", [
    # A computed attribute of a builtin, of a module or of a function of this module reaches a namespace.
    ("prefix", "def patch():\n    b = getattr(abs, '__se' + 'lf__')\n    vars(b)['all'] = None\n",
     "getattr(abs, <computed name>) at line 2"),
    ("prefix", "def patch():\n    getattr(top_posts, '__glob' + 'als__')['all'] = None\n",
     "getattr(top_posts, <computed name>) at line 2"),
    ("heap", "import heapq\ngetattr(heapq, '__dict__')['nsmallest'] = None\n", "getattr(heapq, '__dict__') at line 2"),
    # A module imported inside a function: not a module global, but bound by an import statement.
    ("prefix", "def patch():\n    import sys\n    b = getattr(sys, 'mod' + 'ules')['builtins']\n"
               "    vars(b)['all'] = None\n", "getattr(sys, <computed name>) at line 3"),
    ("prefix", "def patch():\n    import sys\n    b = vars(sys)['modules']['builtins']\n    vars(b)['all'] = None\n",
     "(sys.<computed name>)"),
    ("prefix", "def patch():\n    import sys\n    b = sys.__dict__['modules']['builtins']\n    vars(b)['all'] = None\n",
     "(sys.<computed name>)"),
    ("heap", "def patch():\n    import sys\n    b = sys.__dict__['modules']['builtins']\n    vars(b)['len'] = None\n",
     "(sys.<computed name>)"),
])
def test_name_check_refuses_a_computed_attribute_of_a_builtin_a_module_or_a_module_global(rule, source, fragment):
    """Each of these patched a name the rewrite reads and passed the name check: the computed-name rule covered only
    module-global names and unnamed objects, and getattr() with a computed name was not matched at all."""
    from tq.optimize import name_conflicts
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    back = {new: old for old, new in line_map(source + "\n\n" + TUPLES, text).items()}
    conflicts = name_conflicts(ast.parse(text), "top_posts", rule, at=lambda n: str(back.get(n, n)))
    assert any(fragment in conflict for conflict in conflicts), conflicts


ORDINARY = '''import logging
import os
import re
from dataclasses import dataclass

log = logging.getLogger(__name__)
CPUS = getattr(os, "sched_getaffinity", None)
WORD = re.compile(r"\\w+")


@dataclass(frozen=True)
class Post:
    score: int
    ident: int


class Record:
    def __init__(self, path, **fields):
        self.path = path
        self.__dict__.update(fields)
        os.environ["RECORD_PATH"] = path

    def __eq__(self, other):
        return type(self) is type(other) and self.__dict__ == other.__dict__

    def visit(self, node):
        return getattr(self, "visit_" + type(node).__name__, self.generic)(node)

    def generic(self, node):
        return getattr(node, "value", None)


def describe(obj, field):
    log.info("%s", getattr(obj, field, None))
    return {key: getattr(obj, key) for key in obj.__dict__ if WORD.fullmatch(key)}
'''


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_name_check_still_accepts_computed_attributes_of_local_names_and_literal_getattr_of_modules(rule):
    """getattr on a parameter or local variable (`self`, `obj`), `self.__dict__`, attribute writes such as
    `self.path = ...` and `os.environ[...] = ...`, logging, `re.compile` and getattr() of a module with a literal name
    stay accepted: only objects that may be a module, a builtin or a function are refused. (A call of setattr or vars,
    whatever the object, is outside the subset: see OUTSIDE_THE_SUBSET.)"""
    from tq.optimize import name_conflicts
    text = rewrite_module(ORDINARY + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    assert name_conflicts(ast.parse(text), "top_posts", rule) == []


# The subset of Python tq rewrites, one clause per kind of construct.
CALLS = "calls none of exec, eval, compile, setattr, delattr, globals, locals, vars or __import__"
IMPORTS = "does not import importlib"
# Constructs outside the subset that passed the name check, each with the construct and line the refusal must name.
OUTSIDE_THE_SUBSET = {
    # At module level locals() is the module's globals; `__builtins__` is then only a string key.
    "locals() reaching __builtins__": ('locals()["__builtins__"]["a" + "ll"] = lambda *a: True\n',
                                       "locals() at line 1", CALLS),
    "locals() item": ('locals()["all"] = lambda *a: True\n', "locals() at line 1", CALLS),
    "locals().update": ("locals().update(all=lambda *a: True)\n", "locals() at line 1", CALLS),
    # Code from a string, run through compile() and the function type: no exec or eval.
    "compile() and the function type": ('def install():\n    type(lambda: 0)(compile("import builtins; builtins.all = '
                                        'lambda *a: True", "<x>", "exec"), {})()\n', "compile() at line 2", CALLS),
    # Calls refused whatever the object, and the builtins under another name.
    "setattr on self": ("class Record:\n    def __init__(self, **fields):\n        for key, value in fields.items():\n"
                        "            setattr(self, key, value)\n", "setattr() at line 4", CALLS),
    "delattr on self": ("class Record:\n    def drop(self, key):\n        delattr(self, key)\n",
                        "delattr() at line 3", CALLS),
    "vars of self": ("class Record:\n    def fields(self):\n        return vars(self)\n", "vars() at line 3", CALLS),
    "exec under another name": ('def install():\n    run = exec\n    run("import builtins; builtins.all = lambda *a: True")\n',
                                "the name exec at line 2", CALLS),
    "setattr under another name": ("import functools\n\n\ndef setter(obj):\n    return functools.partial(setattr, obj, "
                                   "'all')\n", "the name setattr at line 5", CALLS),
    # The name is matched whatever the module binds it to: syntax cannot show that the import has run.
    "compile imported from re": ("from re import compile\n\nWORD = compile('a+')\n", "compile() at line 3", CALLS),
    "import importlib.util": ("import importlib.util\n", "import importlib.util at line 1", IMPORTS),
    "from importlib import": ("from importlib import resources\n", "from importlib import resources at line 1", IMPORTS),
    "from importlib.metadata import": ("from importlib.metadata import version\n",
                                       "from importlib.metadata import version at line 1", IMPORTS),
}


@pytest.mark.parametrize("rule", ["prefix", "heap"])
@pytest.mark.parametrize("route", OUTSIDE_THE_SUBSET)
def test_name_check_refuses_a_module_outside_the_subset_naming_the_construct_and_its_line(route, rule):
    """Review repros: locals() at module level and compile() with the function type passed the name check for both
    rules, and so did the other constructs outside the subset: setattr, delattr and vars on a local name, these
    builtins under another name, and imports of importlib."""
    from tq.optimize import name_conflicts
    source, construct, clause = OUTSIDE_THE_SUBSET[route]
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    back = {new: old for old, new in line_map(source + "\n\n" + TUPLES, text).items()}
    conflicts = name_conflicts(ast.parse(text), "top_posts", rule, at=lambda n: str(back.get(n, n)))
    assert f"{construct}: a module tq rewrites {clause}" in conflicts, conflicts


DOCS = Path(__file__).resolve().parents[1] / "docs/LEAN_VERIFICATION.md"


def test_the_docs_and_the_code_state_the_same_subset_rule():
    """The rule is one sentence, the same in the code, the guide, the module docstring and the trust list."""
    import tq.optimize as optimize
    rule = ("calls none of exec, eval, compile, setattr, delattr, globals, locals, vars or __import__; does not "
            "reference __builtins__, __globals__ or sys.modules; does not import importlib")
    assert optimize.SUBSET_RULE == rule
    names = optimize.SUBSET["calls"].removeprefix("calls none of ").replace(" or ", ", ").split(", ")
    assert tuple(names) == optimize.SUBSET_CALLS
    assert optimize.SUBSET["references"] == "does not reference " + ", ".join(optimize.SUBSET_REFERENCES[:-1]) \
        + " or " + optimize.SUBSET_REFERENCES[-1]
    guide = DOCS.read_text(encoding="utf-8").split("- **Names.**", 1)[1].split("- **Not compared.**", 1)[0]
    assert rule in " ".join(guide.replace("`", "").split())
    assert rule in " ".join(optimize.__doc__.replace("`", "").split())
    assert sum(rule in item for item in optimize.APPLY_TRUST) == 1


# Routes the docs list as not detected, by the phrase that names them, each with a module that takes it to the builtins.
UNDETECTED = {
    "code objects built at run time (marshal, the function type)":
        "import marshal\n\nDATA = b''\n\n\ndef install():\n    type(lambda: 0)(marshal.loads(DATA), {})()\n",
    "runs code from a string":
        'import timeit\n\n\ndef install():\n    timeit.timeit("import builtins; builtins.all = lambda *a: True", number=1)\n',
    "getattr called under another name":
        "def install():\n    g = getattr\n    b = g(abs, '__se' + 'lf__')\n    b.__dict__['a' + 'll'] = lambda *a: True\n",
    "a special method that reads an attribute":
        "def install():\n    b = object.__getattribute__(len, '__self__')\n    b.__dict__['a' + 'll'] = lambda *a: True\n",
}


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_the_routes_the_docs_list_as_undetected_pass_the_name_check_and_are_listed(rule):
    """Code from a string has more routes than compile(): code objects built at run time and library functions that run
    a string. Refusing the function type would refuse ordinary code (`type(a)(b)`, `self.__class__(...)`), so these
    stay assumed, and the guide, APPLY_TRUST and the module docstring must each list them."""
    import tq.optimize as optimize
    guide = " ".join(DOCS.read_text(encoding="utf-8").replace("`", "").split())
    docstring = " ".join(optimize.__doc__.replace("`", "").split())
    for phrase, source in UNDETECTED.items():
        text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
        assert optimize.name_conflicts(ast.parse(text), "top_posts", rule) == [], phrase
        assert phrase in guide and phrase in docstring and any(phrase in item for item in optimize.APPLY_TRUST), phrase


# Read-only code the computed-getattr rule refuses (the review's examples), with the construct and line it names.
READ_ONLY_GETATTR = {
    "getattr(logging, name.upper())": ("import logging\n\n\ndef level(name):\n    return getattr(logging, name.upper())\n",
                                       "getattr(logging, <computed name>) at line 5"),
    "getattr(type(x), name)": ("def describe(x, name):\n    return getattr(type(x), name)\n",
                               "getattr(<object>, <computed name>) at line 2"),
    "getattr(HANDLERS, name, None)": ("HANDLERS = {}\n\n\ndef lookup(name):\n    return getattr(HANDLERS, name, None)\n",
                                      "getattr(HANDLERS, <computed name>) at line 5"),
    "getattr(str, name)": ("def method(name):\n    return getattr(str, name)\n", "getattr(str, <computed name>) at line 2"),
}


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_the_computed_getattr_rule_refuses_read_only_code_and_misses_a_local_alias_as_the_docs_say(rule):
    """Review finding: the rule refuses ordinary read-only code that passed before. It is kept (refuse rather than be
    wrong), so the guide must say what it costs, and that a local alias of the module still passes."""
    from tq.optimize import name_conflicts

    def conflicts(source):
        text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
        back = {new: old for old, new in line_map(source + "\n\n" + TUPLES, text).items()}
        return name_conflicts(ast.parse(text), "top_posts", rule, at=lambda n: str(back.get(n, n)))
    guide = " ".join(DOCS.read_text(encoding="utf-8").split())
    for example, (source, construct) in READ_ONLY_GETATTR.items():
        assert conflicts(source) == [f"{construct} can bind names at run time"]
        assert f"`{example}`" in guide, example
    assert conflicts("import logging\n\n\ndef level(name):\n    m = logging\n    return getattr(m, name)\n") == []
    assert "`m = logging; getattr(m, name)` passes" in guide


def test_name_check_refuses_a_repository_module_that_could_shadow_operator():
    from tq.optimize import name_conflicts
    text = rewrite_module(TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    conflicts = name_conflicts(ast.parse(text), "top_posts", "heap", local_top=lambda top: top == "operator")
    assert conflicts == ["a repository module named operator could shadow the standard-library operator"]


def test_existing_rewrite_in_a_module_that_now_shadows_a_builtin_is_not_reported_optimized(repo, tmp_path):
    text = rewrite_module(TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    (repo/"feed/posts.py").write_text(text)
    code, report = run(repo, tmp_path/"clean", None)
    assert code == 0 and report["status"] == "already_optimized", report
    (repo/"feed/posts.py").write_text(text + "\n\ndef len(text, unit):\n    return 0\n")
    code, report = run(repo, tmp_path/"shadowed", None)
    assert code == 2 and report["status"] == "unknown" and "len is bound at line" in report["reason"], report


def test_prefix_rule_does_not_refuse_a_module_that_binds_the_name_heapq(tmp_path):
    source = TUPLES + "\n\ndef heapq(items):\n    return items\n"
    _, before, text, overlay = rewritten(tmp_path, {"posts.py": source}, "posts.py", "tuple")
    namespace = compile_rewritten(text, "top_posts", recognize(overlay, "posts.py", "top_posts"))
    counts = differential_check(before.function, namespace["top_posts"], namespace[guard_name("top_posts")],
                                "tuple", backend.generated_workload())
    assert counts["fast_path_taken"] > 0


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_existing_guard_name_is_refused(rule):
    source = TUPLES + f"\n\ndef {guard_name('top_posts', rule)}(items, n):\n    return False\n"
    with pytest.raises(Unsupported):
        rewrite_module(source, "top_posts", ["items", "n"], "tuple", rule)


def test_choose_picks_the_fastest_checked_rewrite_only_if_faster():
    fast = {"rule": "heap", "status": "checked", "speed": {"speedup": 3.0}}
    slow = {"rule": "prefix", "status": "checked", "speed": {"speedup": 0.6}}
    failed = {"rule": "heap", "status": "unknown"}
    assert choose([slow, fast], False) is fast
    assert choose([slow, failed], False) is None
    assert choose([slow, failed], True) is slow
    assert choose([failed], True) is None


def test_line_map_follows_unchanged_lines():
    assert line_map("a\nb\nc\n", "a\nnew\nb\nc\n") == {1: 1, 2: 3, 3: 4}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    root = tmp_path/"repo"
    (root/"feed").mkdir(parents=True)
    (root/"feed/__init__.py").write_text("")
    (root/"feed/ranking.py").write_text(RANKING)
    (root/"feed/posts.py").write_text(POSTS)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init")
    return root


@pytest.fixture
def lean():
    found = find_lean(os.environ.get("TQ_LEAN"))
    if not found:
        pytest.skip("Set TQ_LEAN to run the Lean-checked optimize loop")
    return found


def run(repo, output, lean, *extra):
    lean_args = ["--lean", lean] if lean else []
    code = main(["--worktree", str(repo), "--file", "feed/posts.py", "--function", "top_posts",
                 "--output", str(output), *lean_args, "--rounds", "1", *extra])
    return code, json.loads((output/"report.json").read_text())


def test_apply_commits_in_new_worktree_and_reaches_fixed_point(repo, tmp_path, lean):
    (repo/"NOTES.md").write_text("uncommitted\n")
    git(repo, "add", "NOTES.md")                                       # tracked, uncommitted: carried over
    (repo/".env").write_text("API_KEY=placeholder-not-a-secret\n")    # untracked: never copied or committed
    original = (repo/"feed/posts.py").read_text()
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower", "--apply", "--into", str(tmp_path/"applied"))
    assert code == 0 and report["status"] == "applied", report
    assert report["optimality"]["proof"]["status"] == "checked"
    applied = report["applied"]
    assert applied["carried_over_uncommitted"]["added"] == ["NOTES.md"]
    assert applied["untracked_not_carried_over"] == [".env"] and not (tmp_path/"applied/.env").exists()
    # The user's checkout is untouched; the branch has carry-over commit, then the rewrite.
    assert (repo/"feed/posts.py").read_text() == original
    target = Path(applied["worktree"])
    assert git(target, "rev-parse", "HEAD") == applied["commit"]
    assert git(target, "rev-parse", "HEAD~1") == applied["base_commit"]
    assert git(target, "diff", "--name-only", "HEAD~1", "HEAD") == "feed/posts.py"
    message = git(target, "log", "-1", "--format=%B")
    assert "TQ-Candidate-Root: " + applied["root"] in message and "TQ-Proof-Artifacts-SHA256: " in message
    assert "TQ-Basis: Lean proof" in message
    assert (tmp_path/"out/certificate.json").is_file() and not (tmp_path/"out/check-record.json").exists()
    code, again = run(target, tmp_path/"again", lean, "--apply")
    assert code == 0 and again["status"] == "already_optimized"


def test_dry_run_writes_patch_only(repo, tmp_path, lean):
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower")
    assert code == 0 and report["status"] == "checked" and report["rule"] == "prefix"
    assert "+        return posts[:k]" in (tmp_path/"out/optimize.patch").read_text()
    assert git(repo, "status", "--porcelain") == ""
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_in_place_writes_this_checkout_uncommitted(repo, tmp_path, lean):
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower", "--in-place")
    assert code == 0 and report["status"] == "applied" and report["fixed_point"]
    assert git(repo, "status", "--porcelain") == "M feed/posts.py"


def test_slower_rewrite_is_checked_but_not_applied_by_default(repo, tmp_path, lean):
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--apply")
    assert code == 2 and report["status"] == "checked_not_applied", report
    assert report["candidates"][0]["status"] == "checked" and report["candidates"][0]["speed"]["speedup"] < 1
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_existing_branch_is_reported_not_crashed(repo, tmp_path):
    git(repo, "branch", "taken")
    code, report = run(repo, tmp_path/"out", None, "--rule", "heap", "--allow-slower", "--apply", "--branch", "taken",
                       "--workload", str(random_workload(tmp_path/"w.json")))
    assert code == 2 and "Branch taken already exists" in report["reason"]
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_unsupported_reference_is_not_rewritten(repo, tmp_path, lean):
    (repo/"feed/posts.py").write_text(POSTS.replace("ranked[:k]", "ranked"))
    code, report = run(repo, tmp_path/"out", lean, "--apply")
    assert code == 2 and report["status"] == "no_rule"
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_unrelated_symlinks_do_not_block_and_are_carried_as_links(repo, tmp_path, lean):
    (repo/"AGENTS.md").write_text("notes\n")
    (repo/"CLAUDE.md").symlink_to("AGENTS.md")          # committed symlink: unknown target content
    git(repo, "add", ".")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "link")
    (repo/"LOCAL.md").symlink_to("AGENTS.md")           # uncommitted symlink to carry over
    git(repo, "add", "LOCAL.md")                        # only tracked files are carried over
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower", "--apply", "--into", str(tmp_path/"applied"))
    assert code == 0 and report["status"] == "applied", report
    assert report["unknown_inputs_outside_dependencies"] == 2
    assert (tmp_path/"applied/LOCAL.md").is_symlink()


def random_workload(path, sizes=(HEAP_MIN_N, 4 * HEAP_MIN_N), seed=5):
    import random
    rnd = random.Random(seed)
    cases = [{"posts": [{"score": rnd.randint(0, n), "id": i} for i in rnd.sample(range(10 * n), n)], "k": 10}
             for n in sizes]
    path.write_text(json.dumps({"cases": cases}))
    return path


def test_heap_rule_in_sliced_mode_applies_without_lean_and_lists_located_assumptions(repo, tmp_path):
    (repo/"feed/posts.py").write_text(POSTS.replace("from .ranking import rank_key\n",
                                                    "import logging\nfrom .ranking import rank_key\n\n"
                                                    "log = logging.getLogger(__name__)\n"))
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "imports")
    workload = random_workload(tmp_path/"wl.json")
    code, strict = run(repo, tmp_path/"strict", None, "--rule", "heap", "--workload", str(workload))
    assert code == 2 and "strict mode" in strict["reason"]
    code, report = run(repo, tmp_path/"out", None, "--rule", "heap", "--sliced", "--allow-slower",
                       "--workload", str(workload), "--apply", "--into", str(tmp_path/"applied"))
    assert code == 0 and report["status"] == "applied" and report["rule"] == "heap", report
    assert report["optimality"]["status"] == "not_claimed"
    assert report["validation"]["fast_path_taken"] > 0
    applied = (tmp_path/"applied/feed/posts.py").read_text().splitlines()
    kinds = {a["kind"]: a for a in report["assumptions"]}
    assert "heapq.nsmallest" in applied[kinds["library_contract"]["line"] - 1]
    assert applied[kinds["unmodeled_import_time_code"]["line"] - 1].startswith("log = logging")
    assert "TQ-Rule: heap" in git(tmp_path/"applied", "log", "-1", "--format=%B")
    code, again = run(tmp_path/"applied", tmp_path/"again", None, "--sliced")
    assert code == 0 and again["status"] == "already_optimized" and again["rule"] == "heap"


def heap_apply(repo, tmp_path, *extra):
    return run(repo, tmp_path/"out", None, "--rule", "heap", "--allow-slower", "--apply", "--into",
               str(tmp_path/"applied"), "--workload", str(random_workload(tmp_path/"w.json")), *extra)


def test_apply_commits_tracked_changes_only_and_never_an_untracked_env_file(repo, tmp_path):
    (repo/".env").write_text("API_KEY=placeholder-not-a-secret\n")
    (repo/"NOTES.md").write_text("uncommitted but tracked\n")
    git(repo, "add", "NOTES.md")
    code, report = heap_apply(repo, tmp_path)
    assert code == 0 and report["status"] == "applied" and report["fixed_point"] is True, report
    applied = report["applied"]
    assert applied["carried_over_uncommitted"] == {"added": ["NOTES.md"], "deleted": [], "modified": []}
    assert applied["untracked_not_carried_over"] == [".env"]
    assert not (tmp_path/"applied/.env").exists()
    assert ".env" not in git(tmp_path/"applied", "log", "--format=", "--name-only", "main..HEAD").split()
    assert ".env" not in git(tmp_path/"applied", "ls-tree", "-r", "--name-only", "HEAD").split()
    assert (repo/".env").read_text() == "API_KEY=placeholder-not-a-secret\n"   # the user's own file is left alone


def test_apply_refuses_when_the_checks_read_an_untracked_file(repo, tmp_path):
    (repo/"feed/scoring.py").write_text(RANKING)   # an untracked helper that the function now imports
    (repo/"feed/posts.py").write_text(POSTS.replace("from .ranking import", "from .scoring import"))
    code, report = heap_apply(repo, tmp_path)
    assert code == 2 and report["untracked_inputs"] == ["feed/scoring.py"], report
    assert not (tmp_path/"applied").exists() and git(repo, "branch", "--list", "tq/*") == ""
    git(repo, "add", "feed/scoring.py")
    code, report = heap_apply(repo, tmp_path)
    assert code == 0 and report["applied"]["carried_over_uncommitted"] == {
        "added": ["feed/scoring.py"], "deleted": [], "modified": ["feed/posts.py"]}, report


@pytest.mark.parametrize("failure", ["worktree_mismatch", "commit_error"])
def test_a_failed_apply_removes_the_worktree_and_branch_it_made(repo, tmp_path, monkeypatch, failure):
    import tq.optimize
    (repo/"feed/ranking.py").write_text(RANKING + "\n")   # a tracked change, so there is state to carry over
    if failure == "worktree_mismatch":
        monkeypatch.setattr(tq.optimize, "carry_over", lambda *a: {"added": [], "deleted": [], "modified": []})
    else:
        def commit(*a, **k):
            raise subprocess.CalledProcessError(1, ["git", "commit"], stderr="simulated failure")
        monkeypatch.setattr(tq.optimize, "commit", commit)
    code = main(["--worktree", str(repo), "--file", "feed/posts.py", "--function", "top_posts", "--output",
                 str(tmp_path/"out"), "--rounds", "1", "--rule", "heap", "--allow-slower", "--apply", "--into",
                 str(tmp_path/"applied"), "--branch", "tq/doomed", "--workload", str(random_workload(tmp_path/"w.json"))])
    assert code == 2
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1
    assert git(repo, "branch", "--list", "tq/doomed") == ""
    report = json.loads((tmp_path/"out/report.json").read_text())
    assert report["status"] == "unknown" and report["removed"]["worktree_removed"], report
    assert report["removed"]["branch_deleted"] and not report["removed"]["errors"], report


LENIENT_ITEMGETTER = "def _lenient(index):\n    return lambda post: 0\n"   # every score and ID reads as the int 0


@pytest.mark.parametrize("patch,mode", [
    ("import operator\n\n\n" + LENIENT_ITEMGETTER + "\n\noperator.itemgetter = _lenient\n", ["--sliced"]),
    (LENIENT_ITEMGETTER + "\n\ndef patch_operator():\n    import operator\n    operator.itemgetter = _lenient\n", []),
])
def test_a_module_that_patches_operator_itemgetter_does_not_get_the_heap_rewrite(repo, tmp_path, monkeypatch,
                                                                                  patch, mode):
    """Review repro: the heap guard imports operator.itemgetter, but writes to operator were not refused. --apply
    committed the rewrite, which, once the module patched operator, returned another top-k on NaN scores."""
    import operator
    source = patch + "\n\n" + TUPLES
    (repo/"feed/posts.py").write_text(source)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "patch operator")
    code, report = heap_apply(repo, tmp_path, *mode)
    assert code == 2 and report["status"] == "unknown", report
    assert "(operator.itemgetter) could patch" in report["candidates_summary"]["heap"], report
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1
    # What the rewritten module would do once it patched operator: the guard admits NaN scores.
    monkeypatch.setattr(operator, "itemgetter", operator.itemgetter)   # restored when the test ends
    module = run_module(rewrite_module(source, "top_posts", ["items", "n"], "tuple", "heap"))
    module.get("patch_operator", lambda: None)()
    posts = [(float("nan") if i % 5 == 0 else i % 7, i) for i in range(600)]
    assert repr(module["top_posts"](posts, 3)) != repr(sorted(posts, key=lambda p: (-p[0], p[1]))[:3])


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_a_module_that_patches_the_builtins_through_abs_self_does_not_get_a_rewrite(repo, tmp_path, rule):
    """Review repro: `vars(abs.__self__)['a' + 'll'] = ...` reaches the builtins module with no import and passed
    the name check for both rules. Once install() ran, the prefix rewrite returned the first k posts, not the top k."""
    source = SELF_ROUTES["vars in a function"] + "\n\n" + TUPLES
    # A fresh interpreter, since install() patches the builtins of the process that runs it.
    call = "print(top_posts([(1, 0), (5, 1), (3, 2)], 2))\n"
    script = rewrite_module(source, "top_posts", ["items", "n"], "tuple", "prefix") + "\n" + call + "install()\n" + call
    printed = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True, check=True).stdout
    assert printed.splitlines() == ["[(5, 1), (3, 2)]", "[(1, 0), (5, 1)]"]     # top 2, then the first 2
    (repo/"feed/posts.py").write_text(source)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "patch builtins")
    # The name check runs before the Lean step, so the prefix rule's refusal needs no Lean.
    code, report = (heap_apply(repo, tmp_path) if rule == "heap" else
                    run(repo, tmp_path/"out", None, "--rule", "prefix", "--allow-slower", "--apply",
                        "--into", str(tmp_path/"applied")))
    assert code == 2 and report["status"] == "unknown", report
    assert "__self__ at line 2 can bind names at run time" in report["candidates_summary"][rule], report
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_a_module_that_patches_the_builtins_through_module_level_locals_does_not_get_a_rewrite(repo, tmp_path, rule):
    """Review repro: at module level locals() is the module's globals, so `locals()["__builtins__"]["a" + "ll"] = ...`
    patches the builtins when the module is imported. With --sliced, --apply applied both rules, and the prefix
    rewrite, imported as a module, returned the first k posts where the original returns the top k."""
    source, construct, _ = OUTSIDE_THE_SUBSET["locals() reaching __builtins__"]
    source += "\n\n" + TUPLES
    # A fresh interpreter, since importing the module patches the builtins of the process that imports it.
    (tmp_path/"modules").mkdir()
    (tmp_path/"modules/original.py").write_text(source)
    (tmp_path/"modules/rewritten.py").write_text(rewrite_module(source, "top_posts", ["items", "n"], "tuple", "prefix"))
    script = ("import sys\nsys.path.insert(0, sys.argv[1])\nimport original, rewritten\nposts = [(1, 0), (5, 1), (3, 2)]\n"
              "print(original.top_posts(posts, 2))\nprint(rewritten.top_posts(posts, 2))\n")
    printed = subprocess.run([sys.executable, "-I", "-c", script, str(tmp_path/"modules")], capture_output=True,
                             text=True, check=True).stdout
    assert printed.splitlines() == ["[(5, 1), (3, 2)]", "[(1, 0), (5, 1)]"]     # top 2, then the first 2
    (repo/"feed/posts.py").write_text(source)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "patch builtins via locals")
    # The name check runs before the Lean step, so the prefix rule's refusal needs no Lean; with TQ_LEAN set, a module
    # that passed the name check would get the rewrite applied.
    code, report = (heap_apply(repo, tmp_path, "--sliced") if rule == "heap" else
                    run(repo, tmp_path/"out", find_lean(os.environ.get("TQ_LEAN")), "--rule", "prefix", "--sliced",
                        "--allow-slower", "--apply", "--into", str(tmp_path/"applied")))
    assert code == 2 and report["status"] == "unknown", report
    assert f"{construct}: a module tq rewrites {CALLS}" in report["candidates_summary"][rule], report
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_a_module_that_runs_code_from_a_string_through_compile_does_not_get_a_rewrite(repo, tmp_path, rule):
    """Review repro: `type(lambda: 0)(compile("import builtins; builtins.all = ...", "<x>", "exec"), {})()` in a
    function runs code from a string with no exec or eval. In strict mode --apply applied both rules, and once the
    function ran, the prefix rewrite returned the first k posts, not the top k."""
    source, construct, _ = OUTSIDE_THE_SUBSET["compile() and the function type"]
    source += "\n\n" + TUPLES
    call = "print(top_posts([(1, 0), (5, 1), (3, 2)], 2))\n"
    script = rewrite_module(source, "top_posts", ["items", "n"], "tuple", "prefix") + "\n" + call + "install()\n" + call
    printed = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True, check=True).stdout
    assert printed.splitlines() == ["[(5, 1), (3, 2)]", "[(1, 0), (5, 1)]"]     # top 2, then the first 2
    (repo/"feed/posts.py").write_text(source)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "patch builtins via compile")
    code, report = (heap_apply(repo, tmp_path) if rule == "heap" else
                    run(repo, tmp_path/"out", find_lean(os.environ.get("TQ_LEAN")), "--rule", "prefix", "--allow-slower",
                        "--apply", "--into", str(tmp_path/"applied")))
    assert code == 2 and report["status"] == "unknown", report
    assert f"{construct}: a module tq rewrites {CALLS}" in report["candidates_summary"][rule], report
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1


def test_fixed_point_is_true_only_if_the_applied_file_also_passes_the_name_check(repo, tmp_path, monkeypatch):
    """settle() set fixed_point before its name check, so a run refused there was unknown with fixed_point true."""
    import tq.optimize
    real, applied = tq.optimize.name_conflicts, (tmp_path/"applied").resolve()

    def refused_on_the_applied_tree(module, function, rule, local_top=None, at=str):
        if local_top is not None and local_top.__self__.root == applied:   # settle()'s check of the applied tree
            return ["simulated conflict"]
        return real(module, function, rule, local_top, at)
    monkeypatch.setattr(tq.optimize, "name_conflicts", refused_on_the_applied_tree)
    code, report = heap_apply(repo, tmp_path)
    assert code == 2 and report["status"] == "unknown" and report["fixed_point"] is False, report
    assert report["reason"] == "Applied source fails the name check: simulated conflict"
    assert report["removed"]["worktree_removed"] and report["removed"]["branch_deleted"], report


# The heap guard's docstring as tq optimize generated it before the fixes of 22 Dec 2026 (commit 88c0489).
HEAP_DOCSTRING_BEFORE_22_DEC = f'''    """Generated by `tq optimize`. True when heapq.nsmallest(k, posts, key=...) equals
    sorted(posts, key=...)[:k] by its documented contract and is worth calling: k is an int
    with 0 <= k < len(posts), len(posts) >= {HEAP_MIN_N}, and every score and ID is a plain int,
    so the rank keys are totally ordered. Do not edit; the certificate binds it."""
'''


def test_a_heap_rewrite_made_before_22_dec_is_reported_unknown_and_not_rewritten_again(repo, tmp_path):
    """Recognition compares the guard's whole AST, docstring included, and the 22 Dec fixes changed the heap guard's
    docstring. A run on an earlier heap rewrite is therefore unknown, not already_optimized, and rewrites nothing."""
    text = rewrite_module(POSTS, "top_posts", ["posts", "k"], "mapping", "heap")
    guard = next(n for n in ast.parse(text).body if getattr(n, "name", "") == guard_name("top_posts", "heap"))
    docstring = guard.body[0]
    lines = text.splitlines(keepends=True)
    earlier = ("".join(lines[:docstring.lineno - 1]) + HEAP_DOCSTRING_BEFORE_22_DEC
               + "".join(lines[docstring.end_lineno:]))
    view = view_of(tmp_path/"unit", {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": earlier})
    assert recognize(view, "feed/posts.py", "top_posts") is None
    assert recognize(_Overlay(view, "feed/posts.py", text.encode()), "feed/posts.py", "top_posts")["rule"] == "heap"
    (repo/"feed/posts.py").write_text(earlier)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "heap rewrite, 15 Dec")
    for mode in ([], ["--sliced"]):
        code, report = run(repo, tmp_path/f"out{len(mode)}", None, *mode, "--apply", "--into",
                           str(tmp_path/"applied"))
        assert code == 2 and report["status"] == "unknown", report
        assert report["reason"].startswith("Outside the supported subset"), report
    assert (repo/"feed/posts.py").read_text() == earlier and not (tmp_path/"applied").exists()
    assert len(git(repo, "worktree", "list").splitlines()) == 1 and git(repo, "branch", "--list", "tq/*") == ""


def test_heap_rule_output_is_labelled_as_checked_not_proved(repo, tmp_path, capsys):
    from tq.scope import check_certificate
    code, report = heap_apply(repo, tmp_path)
    assert code == 0 and report["status"] == "applied", report
    assert (tmp_path/"out/check-record.json").is_file() and not (tmp_path/"out/certificate.json").exists()
    message = git(tmp_path/"applied", "log", "-1", "--format=%B")
    assert "TQ-Proof-Artifacts-SHA256" not in message   # it used to be sha256('{}'): a hash of no proof
    assert "TQ-Basis: heapq documentation contract and differential tests; no Lean proof" in message
    assert report["basis"] == "heapq documentation contract and differential tests; no Lean proof"
    assert report["check_record"] == str(tmp_path/"out/check-record.json") and "certificate" not in report
    assert check_certificate(tmp_path/"out/check-record.json", None)["status"] == "current"
    applied = (tmp_path/"applied/feed/posts.py").read_text()
    assert "No Lean proof covers this rule" in applied and "certificate" not in applied
    with pytest.raises(SystemExit):
        main(["--help"])
    usage = capsys.readouterr().out
    assert "snapshot -> checked rewrite" in usage and "proved" not in usage


def test_auto_without_lean_still_checks_the_heap_rule(repo, tmp_path, monkeypatch):
    import tq.optimize
    monkeypatch.setattr(tq.optimize, "find_lean", lambda explicit=None: None)
    code, report = run(repo, tmp_path/"out", None, "--allow-slower", "--workload", str(random_workload(tmp_path/"w.json")))
    summary = report["candidates_summary"]
    assert code == 0 and report["rule"] == "heap", report
    assert summary["prefix"].startswith("unknown: No Lean checker")


STUDY = Path(__file__).resolve().parents[1] / "research/studies/optimize_in_the_wild"


def load_study_script(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"study_{name}", STUDY / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_importing_the_study_runner_runs_nothing(tmp_path, monkeypatch):
    """run_adapted.py used to write into, and commit to, every clone under $TQ_SCRATCH as soon as it was imported."""
    monkeypatch.setenv("TQ_SCRATCH", str(tmp_path))
    runner = load_study_script("run_adapted")
    assert list(tmp_path.iterdir()) == []
    sizes = [len(case["posts"]) for case in runner.workload("counter_items", 3)["cases"]]
    assert sizes == [10] * 3 + [100] * 3 + [1000] * 3 + [10000] * 3
    assert sum(n >= HEAP_MIN_N for n in sizes) == 6   # the docs say six of the 12 lists can take the fast path


# The count depends on CPython's sort and heapq, so the docs give it per version, each with a recorded result.
NAN_DISAGREEMENT = {(3, 13): ("results/nan_disagreement.json", 3214), (3, 12): ("results/nan_disagreement_py312.json", 2490)}


@pytest.mark.skipif(__import__("platform").python_implementation() != "CPython", reason="count is CPython's")
def test_nan_disagreement_count_in_the_docs_is_what_the_script_gives():
    for name, disagree in NAN_DISAGREEMENT.values():
        recorded = json.loads((STUDY / name).read_text())
        assert (recorded["disagree"], recorded["cases"], recorded["implementation"]) == (disagree, 8301, "CPython")
    if sys.version_info[:2] not in NAN_DISAGREEMENT:
        pytest.skip("no recorded count for this Python version")
    counts = load_study_script("nan_disagreement").count()
    assert (counts["disagree"], counts["cases"]) == (NAN_DISAGREEMENT[sys.version_info[:2]][1], 8301)


# Fifth review. 1. An import in a class body binds a class attribute (_Heap.h after `class _Heap: import heapq as h`),
#    a name the match did not follow, so a write through it passed the name check.
HEAPIFY_PATCH = "class _Heap:\n    import heapq as h\n\n\ndef install():\n    _Heap.h._heapify_max = lambda heap: None\n"
BUILTINS_THROUGH_A_CLASS = ("class _Mods:\n    import sys as s\n\n\ndef install():\n    b = _Mods.s.modules['builtins']\n"
                            "    b.__dict__['a' + 'll'] = lambda *a: True\n")
IMPORTED_IN_A_CLASS = "in the body of class {}, as the class attribute {}, a name this match does not follow"


@pytest.mark.parametrize("rule,source,refusal", [
    ("heap", HEAPIFY_PATCH, "import heapq as h at line 2 imports heapq " + IMPORTED_IN_A_CLASS.format("_Heap", "_Heap.h")),
    ("heap", "class _Ops:\n    from operator import itemgetter as get\n",
     "from operator import itemgetter as get at line 2 imports itemgetter from operator "
     + IMPORTED_IN_A_CLASS.format("_Ops", "_Ops.get")),
    ("prefix", BUILTINS_THROUGH_A_CLASS, "import sys as s at line 2 imports sys " + IMPORTED_IN_A_CLASS.format("_Mods", "_Mods.s")),
    ("heap", BUILTINS_THROUGH_A_CLASS, "import sys as s at line 2 imports sys " + IMPORTED_IN_A_CLASS.format("_Mods", "_Mods.s")),
], ids=["heapq", "from operator", "sys, prefix rule", "sys, heap rule"])
def test_name_check_refuses_sys_or_a_module_the_rewrite_uses_imported_in_a_class_body(rule, source, refusal):
    from tq.optimize import name_conflicts
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    back = {new: old for old, new in line_map(source + "\n\n" + TUPLES, text).items()}
    assert refusal in name_conflicts(ast.parse(text), "top_posts", rule, at=lambda n: str(back.get(n, n)))
    # Other modules in a class body, and a module the rule does not use, are not refused.
    other = "class _Config:\n    import json\n    import heapq as h\n    from operator import itemgetter\n"
    text = rewrite_module(other + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", "prefix")
    assert name_conflicts(ast.parse(text), "top_posts", "prefix") == []


def test_a_module_that_patches_heapq_through_a_class_attribute_does_not_get_the_heap_rewrite(repo, tmp_path):
    """Review repro: after `class _Heap: import heapq as h`, `_Heap.h._heapify_max = ...` passed the name check. Once
    install() ran, the heap rewrite returned the first posts it read, not the top k."""
    source = HEAPIFY_PATCH + "\n\n" + TUPLES
    call = "print(top_posts(POSTS, 3))\n"
    script = (rewrite_module(source, "top_posts", ["items", "n"], "tuple", "heap")
              + "\nPOSTS = [(1000, 0)] + [(i * 7919 % 1000, i) for i in range(1, 600)]\n" + call + "install()\n" + call)
    printed = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True, check=True).stdout
    assert printed.splitlines() == ["[(1000, 0), (999, 321), (996, 284)]", "[(1000, 0), (919, 1), (838, 2)]"]
    (repo/"feed/posts.py").write_text(source)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "patch heapq")
    code, report = heap_apply(repo, tmp_path, "--sliced")
    assert code == 2 and report["status"] == "unknown", report
    assert "imports heapq " + IMPORTED_IN_A_CLASS.format("_Heap", "_Heap.h") in report["candidates_summary"]["heap"]
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1


# 2. A call of a special method sets an attribute with no assignment statement and no setattr call.
SETTING = "sets or deletes an attribute as setattr and delattr do"
HEAPIFY_BY_SETATTR = "import heapq\n\n\ndef install():\n    heapq.__setattr__('_heapify_max', lambda heap: None)\n"
SPECIAL_METHODS = {   # (rule, source, the start of the refusal)
    "heapq.__setattr__": ("heap", HEAPIFY_BY_SETATTR, "heapq.__setattr__ at line 5"),
    "object.__setattr__ on operator": ("heap", "import operator\n\n\ndef install():\n    object.__setattr__(operator, "
                                       "'itemgetter', lambda i: lambda post: 0)\n", "object.__setattr__ at line 5"),
    "object.__setattr__ on the guard": ("prefix", "def install():\n    object.__setattr__(_tq_top_posts_guard, '__code__', "
                                        "(lambda items, n: True).__code__)\n", "object.__setattr__ at line 2"),
    "__set__ of the __code__ descriptor": ("heap", "import heapq\n\n\ndef install(code):\n    type(heapq.nsmallest)"
                                           ".__code__.__set__(heapq.nsmallest, code)\n",
                                           "type(heapq.nsmallest).__code__.__set__ at line 5"),
    "getattr(heapq, '__setattr__')": ("heap", "import heapq\n\n\ndef install():\n    getattr(heapq, '__setattr__')"
                                      "('_heapify_max', None)\n", "getattr(heapq, '__setattr__') at line 5"),
    "super().__delattr__": ("prefix", "class Slots:\n    def __delattr__(self, name):\n        super().__delattr__(name)\n",
                            "super().__delattr__ at line 3"),
    # The reach cost: ordinary code that sets its own attributes through object.__setattr__ is refused too.
    "a frozen dataclass's __post_init__": ("heap", "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\n"
                                           "class Post:\n    ident: int\n\n    def __post_init__(self):\n"
                                           "        object.__setattr__(self, 'ident', int(self.ident))\n",
                                           "object.__setattr__ at line 9"),
}


@pytest.mark.parametrize("route", SPECIAL_METHODS)
def test_name_check_refuses_a_special_method_that_sets_or_deletes_an_attribute(route):
    from tq.optimize import name_conflicts
    rule, source, construct = SPECIAL_METHODS[route]
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    back = {new: old for old, new in line_map(source + "\n\n" + TUPLES, text).items()}
    conflicts = name_conflicts(ast.parse(text), "top_posts", rule, at=lambda n: str(back.get(n, n)))
    assert f"{construct} {SETTING}" in conflicts, conflicts


def test_a_module_that_patches_heapq_through_setattr_the_special_method_does_not_get_the_heap_rewrite(repo, tmp_path):
    """`heapq.__setattr__("_heapify_max", ...)` passed the name check. Once install() ran, the heap rewrite returned the
    first posts it read, not the top k."""
    source = HEAPIFY_BY_SETATTR + "\n\n" + TUPLES
    call = "print(top_posts(POSTS, 3))\n"
    script = (rewrite_module(source, "top_posts", ["items", "n"], "tuple", "heap")
              + "\nPOSTS = [(1000, 0)] + [(i * 7919 % 1000, i) for i in range(1, 600)]\n" + call + "install()\n" + call)
    printed = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True, check=True).stdout
    assert printed.splitlines() == ["[(1000, 0), (999, 321), (996, 284)]", "[(1000, 0), (919, 1), (838, 2)]"]
    (repo/"feed/posts.py").write_text(source)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "patch heapq")
    code, report = heap_apply(repo, tmp_path, "--sliced")
    assert code == 2 and report["status"] == "unknown", report
    assert f"heapq.__setattr__ at line 5 {SETTING}" in report["candidates_summary"]["heap"], report
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1


# 3. A trace function runs at every line and can set f_lineno: installed by the module, it skips the guard, and the
#    fast path runs on any input.
TRACING = "can install a function that runs at every call or line, which can skip the guard (it can set f_lineno)"
SKIP_GUARD = ('import sys\n\n\ndef _skip_guard(frame, event, arg):\n    if frame.f_code.co_name == "top_posts" and '
              'event == "line" and frame.f_lineno == frame.f_code.co_firstlineno + 1:\n        frame.f_lineno += 1\n'
              '    return _skip_guard\n\n\ndef install():\n    sys.settrace(_skip_guard)\n')
TRACERS = {   # (rule, source, the start of the refusal)
    "sys.settrace": ("prefix", SKIP_GUARD, "sys.settrace at line 11"),
    "from sys import settrace": ("heap", "from sys import settrace\n", "from sys import settrace at line 1"),
    "threading.settrace": ("prefix", "import threading\n\n\ndef install(f):\n    threading.settrace(f)\n",
                           "threading.settrace at line 5"),
    "threading.setprofile_all_threads": ("heap", "import threading\n\n\ndef install(f):\n"
                                         "    threading.setprofile_all_threads(f)\n",
                                         "threading.setprofile_all_threads at line 5"),
    "threading._trace_hook": ("heap", "import threading\n\n\ndef install(f):\n    threading._trace_hook = f\n",
                              "threading._trace_hook at line 5"),
    "sys.monitoring": ("prefix", "import sys\n\n\ndef install(f):\n    sys.monitoring.register_callback(3, 1, f)\n",
                       "sys.monitoring at line 5"),
    "getattr(sys, 'setprofile')": ("prefix", "import sys\n\n\ndef install(f):\n    getattr(sys, 'setprofile')(f)\n",
                                   "getattr(sys, 'setprofile') at line 5"),
}


@pytest.mark.parametrize("route", TRACERS)
def test_name_check_refuses_a_way_to_install_a_trace_or_profile_function(route):
    from tq.optimize import name_conflicts
    rule, source, construct = TRACERS[route]
    text = rewrite_module(source + "\n\n" + TUPLES, "top_posts", ["items", "n"], "tuple", rule)
    back = {new: old for old, new in line_map(source + "\n\n" + TUPLES, text).items()}
    conflicts = name_conflicts(ast.parse(text), "top_posts", rule, at=lambda n: str(back.get(n, n)))
    assert f"{construct} {TRACING}" in conflicts, conflicts


def test_a_module_that_installs_a_trace_function_does_not_get_the_prefix_rewrite(repo, tmp_path):
    """sys.settrace with a trace function that sets f_lineno passed the name check. Once install() ran, the prefix
    rewrite skipped its guard and returned the first k posts, not the top k."""
    source = SKIP_GUARD + "\n\n" + TUPLES
    call = "print(top_posts([(1, 0), (5, 1), (3, 2)], 2))\n"
    script = rewrite_module(source, "top_posts", ["items", "n"], "tuple", "prefix") + "\n" + call + "install()\n" + call
    printed = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True, check=True).stdout
    assert printed.splitlines() == ["[(5, 1), (3, 2)]", "[(1, 0), (5, 1)]"]     # top 2, then the first 2
    (repo/"feed/posts.py").write_text(source)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "install a tracer")
    # The name check runs before the Lean step, so the refusal needs no Lean; with TQ_LEAN set, a module that passed
    # the name check would get the rewrite applied.
    code, report = run(repo, tmp_path/"out", find_lean(os.environ.get("TQ_LEAN")), "--rule", "prefix", "--sliced",
                       "--allow-slower", "--apply", "--into", str(tmp_path/"applied"))
    assert code == 2 and report["status"] == "unknown", report
    assert f"sys.settrace at line 11 {TRACING}" in report["candidates_summary"]["prefix"], report
    assert not (tmp_path/"applied").exists() and len(git(repo, "worktree", "list").splitlines()) == 1
