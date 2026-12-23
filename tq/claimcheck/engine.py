"""Check a code change: for each changed function, look for an input on which the versions differ.

The changed functions are the modified, renamed and affected definitions of each modified file
(functions.changes) and the definitions the change moved from one file to another (moves.pair), which are
compared with their new version (see moved_side)."""
import ast
import json
import os
import sys
import time

from . import functions, infer, moves, repro, sandbox
from .slicer import Resolver, Slicer, attribute_stores, scope_names, top_bindings

DEFAULT_BUDGET = {"max_examples": 200, "seconds": 8.0, "call_timeout": 1.0}
# The classes child.compare gives a moved definition's difference that consists of the module names and paths of the
# move alone, or that is subtle once they are read as one (the same text as child.MODULE_ONLY and MODULE_ALSO).
MODULE_ONLY = "the only difference is the module name the definition moved to"
MODULE_ALSO = "the module name the definition moved to differs too"
REAL_PACKAGES = ()        # every package outside the standard library is a stand-in
INSTALLED = "installed"   # real_packages=INSTALLED: import installed packages for real (runtime.World.is_real)


def repo_top_names(tree, origin):
    """The top-level names the repository's own modules are imported by.  In installed mode these are
    never imported for real, so that a copy of the project installed in site-packages cannot stand in
    for the version under test.  They are the first name under every root the import resolver uses,
    and the outermost package (a directory with an __init__.py, inside one without) anywhere in the
    tree: a monorepo's libs/common/common/ is imported as `common` once it is installed."""
    resolver = Resolver(tree, origin)
    files = [path for path in resolver.file_set if path.endswith(".py")]
    packages = {path.rpartition("/")[0] for path in files if path.endswith("/__init__.py")}
    names = set()
    for path in files:
        for root in resolver.roots:
            if root and not path.startswith(root + "/"):
                continue
            first = (path[len(root) + 1:] if root else path).split("/")[0]
            names.add(first[:-3] if first.endswith(".py") else first)
        directory, outer = path.rpartition("/")[0], None
        while directory and directory in packages:
            outer, directory = directory, directory.rpartition("/")[0]
        if outer:
            names.add(outer.rpartition("/")[2])
    names.discard("")
    return names


def import_paths(exclude=()):
    """Directories on this process's import path that the sandboxed run should search too.  It starts
    with a clean environment and without the user's site directory, so packages found through
    PYTHONPATH or a user install would otherwise be missing there.  The current directory and anything
    under `exclude` (the repository being checked) are left out: the repository's modules must come
    from the version under test, never from disk."""
    skip = [os.path.realpath(p) for p in (*exclude, os.getcwd())]
    out = []
    for entry in sys.path:
        if not entry:
            continue
        real = os.path.realpath(entry)
        if not os.path.isdir(real) or any(real == s or real.startswith(s + os.sep) for s in skip):
            continue
        out.append(real)
    return list(dict.fromkeys(out))


def decorator_names(node):
    out = set()
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        out.add(target.id if isinstance(target, ast.Name) else getattr(target, "attr", ""))
    return out


def split_method(qualname):
    """(class qualname, method name, accessor) for a method: "A.B.f" -> ("A.B", "f", None),
    "A.p.setter" -> ("A", "p", "setter")."""
    accessor = None
    if qualname.endswith((".setter", ".deleter")):
        qualname, _, accessor = qualname.rpartition(".")
    cls, _, name = qualname.rpartition(".")
    return cls, name, accessor


def mangled(cls, name):
    """The attribute name Python stores a class-private method under (`__rotate` in Codec -> `_Codec__rotate`)."""
    if name.startswith("__") and not name.endswith("__"):
        return f"_{cls.split('.')[-1].lstrip('_')}{name}"
    return name


def target(world, qualname):
    module, path = world["entry"]["module"], world["entry"]["path"]
    if "." in qualname:
        cls, name, accessor = split_method(qualname)
        name = mangled(cls, name)
        qualname = f"{cls}.{name}" + (f".{accessor}" if accessor else "")
        out = {"kind": "method", "module": module, "qualname": qualname, "class": cls, "name": name, "path": path}
        if accessor:
            out["accessor"] = accessor
        return out
    return {"kind": "function", "module": module, "qualname": qualname, "path": path}


def class_node(context, qualname):
    """The ClassDef for a class qualname, nested classes included, or None."""
    parts = qualname.split(".")
    node = context.classes.get(parts[0])
    for part in parts[1:]:
        if node is None:
            return None
        node = next((s for s in node.body if isinstance(s, ast.ClassDef) and s.name == part), None)
    return node


def once_lines(node):
    """Lines of a definition that run when it is defined, not on each call: decorators and the signature."""
    first = min([d.lineno for d in node.decorator_list] + [node.lineno])
    return list(range(first, node.body[0].lineno)) if node.body else []


DECLARED = {"hint", "default"}
INFERRED = {"usage", "name"}


def provenance(params, self_spec=None):
    """Where the input types came from: declared (type hints, defaults), inferred (how the
    code uses the parameter, its name) or guessed (nothing known: any value)."""
    sources = [p.get("source", "none") for p in params if p.get("kind") not in ("var_pos", "var_kw")]
    if self_spec:
        sources += [p.get("source", "none") for p in self_spec.get("params", []) if p.get("kind") not in ("var_pos", "var_kw")]
    if any(s not in DECLARED | INFERRED for s in sources):
        return "guessed"
    if any(s in INFERRED for s in sources):
        return "inferred"
    return "declared"


SET_METHODS = {"union", "intersection", "difference", "symmetric_difference"}


def iterates_set(node):
    """Whether a function builds a set (whose iteration order Python leaves unspecified)."""
    if node is None:
        return False
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Set, ast.SetComp)):
            return True
        if isinstance(sub, ast.Call):
            func = sub.func
            if isinstance(func, ast.Name) and func.id in ("set", "frozenset"):
                return True
            if isinstance(func, ast.Attribute) and func.attr in SET_METHODS:
                return True
    return False


def has_set_input(specs):
    """Whether any parameter (or part of one) is declared as a set, whose iteration order Python leaves unspecified."""
    stack = list(specs)
    while stack:
        spec = stack.pop()
        if isinstance(spec, dict):
            if spec.get("t") in ("set", "frozenset"):
                return True
            stack.extend(v for v in spec.values() if isinstance(v, (dict, list)))
        elif isinstance(spec, list):
            stack.extend(spec)
    return False


BISECT = {"bisect", "bisect_left", "bisect_right", "insort", "insort_left", "insort_right"}


def bisected(node):
    """Names of parameters a function passes as the list to a bisect function, which needs it sorted."""
    names = {a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs}
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and sub.args and isinstance(sub.args[0], ast.Name) and sub.args[0].id in names:
            func = sub.func
            name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else None
            if name in BISECT and (isinstance(func, ast.Name) or (isinstance(func.value, ast.Name) and func.value.id == "bisect")):
                out.add(sub.args[0].id)
    return out


def mark_sorted(params, names):
    for p in params:
        spec = p.get("spec")
        if p.get("name") in names and isinstance(spec, dict) and spec.get("t") == "list":
            p["spec"] = {**spec, "sorted": True}
    return params


def grade(counterexample, provenance_label, old_node=None, seed_runs=(), params=(), call_seconds=1.0, removed=()):
    """Tier A: the strongest evidence the checker gives.  Tier B: a reproduced difference with a caveat."""
    caveats = []
    if removed:   # names left undefined in the new version (see mark_undefined)
        names = ", ".join(removed[:6]) + (f" and {len(removed) - 6} more" if len(removed) > 6 else "")
        it, reading = ("it", "reading it") if len(removed) == 1 else ("them", "reading one")
        caveats.append(f"the change removed the binding of {names}, which the new version still reads; the checker "
                       f"leaves {it} undefined, so {reading} raises NameError, as in plain Python unless code outside "
                       f"the module sets {it} (a package initializer, a module the checker does not load)")
    kind = str(counterexample.get("class", ""))
    old, new = counterexample.get("old", {}), counterexample.get("new", {})
    if counterexample.get("difference") == "subtle" and MODULE_ONLY in kind:   # (a moved definition: child.compare)
        caveats.append(MODULE_ONLY)
    elif counterexample.get("difference") == "subtle":
        detail = kind.split(": ", 1)[-1].replace(" (== holds)", "").replace(f" ({MODULE_ALSO})", "")
        apart = "apart from the module name the definition moved to, " if MODULE_ALSO in kind else ""
        if old.get("kind") == "raise" and new.get("kind") == "raise":
            caveats.append(f"{apart}both versions raise {str(old.get('error', '')).rsplit('.', 1)[-1]}; " + detail)
        else:
            caveats.append(f"{apart}the results are equal under ==; " + detail)
    if ("different order" in kind or "order of dict items" in kind) and (iterates_set(old_node) or has_set_input(params)):
        caveats.append("the old version's order may come from iterating a set, which Python leaves unspecified")
    olds = [json.dumps(run.get("old"), sort_keys=True, default=repr) for run in seed_runs if run.get("ran")]
    if len(set(olds)) > 1:
        caveats.append("the old version's own result changes with the hash seed (set or dict ordering)")
    if counterexample.get("phase") == "explicit":
        provenance_label = "call site"
    if counterexample.get("reached_missing_code"):
        caveats.append("the run looked at a stand-in for code the checker does not have: " + ", ".join(counterexample["reached_missing_code"][:2]))
    if counterexample.get("cut_short"):
        caveats.append("the checker cut short a getter that ran past the time limit (" + ", ".join(counterexample["cut_short"][:2])
                       + ") in the copies the difference showed in; the code it interrupted may have left state no caller "
                         "reaches (a lock still held, a flag half set), and the difference may come from that")
    if counterexample.get("raised_in_package"):
        caveats.append("the exception came from inside the installed package " + ", ".join(counterexample["raised_in_package"][:2])
                       + ", which may need settings, files or a network that the sandbox does not provide")
    if counterexample.get("input_notes"):
        caveats.append("edge-case input (" + ", ".join(counterexample["input_notes"]) + ")")
    if provenance_label == "guessed":
        caveats.append("the input's types were guessed (no type hints, defaults or telling use)")
    if new.get("kind") == "raise" and new.get("error") in ("builtins.RecursionError", "RecursionError") \
            and new.get("raised_by") != "raise statement":
        caveats.append("the new version hit the recursion limit")
    if counterexample.get("depth_dependent"):
        caveats.append("the result depends on how deep the stack lets the code recurse (it changed when the call had 40 "
                       "frames less room): the checker's own frames, as well as the code's, can make such a difference")
    if counterexample.get("hang"):   # set by the checker from the outcomes (see child.ran_past_limit), whatever the class says
        caveats.append(f"the new version ran past the time limit ({call_seconds:g} second{'' if call_seconds == 1 else 's'} "
                       "per call in the search, 10 in the confirmation runs): it hangs, or is far slower, on this input")
    if counterexample.get("refused_while_loading"):
        caveats.append("the sandbox refused something while loading one version's code (" + counterexample["refused_while_loading"][0]
                       + "), so that version may not be in the state it would be in outside the sandbox")
    return ("A" if not caveats else "B"), caveats, provenance_label


def mark_undefined(old_slicer, new_slicer, new_world, renamed=None, modules=None):
    """Names the new version reads after the change removed their binding: the old version binds the name at its
    module's top level, or in the same function or one enclosing it (an assignment or import the code still
    reads; `renamed` maps a renamed top-level definition's new name to its old one), and nothing in the new
    version's module can bind it (slicer.defined_names; in a package, no submodule has the name), nor does any
    module the checker loads set it as an attribute (slicer.attribute_stores).  Where a function reads such a
    name, plain Python raises NameError, so the runner leaves it undefined instead of giving it a stand-in, and a
    counterexample found there is graded tier B (see grade): code outside the module can still set the name in
    ways no reading of the slice shows (a setter module the package initializer imports, a loop of setattr calls,
    a decorator that writes the caller's globals).  Every other unbound name keeps its stand-in: one neither
    version binds (it may come from outside the module: a package initializer, builtins installed at run time, a
    host that injects names), a local the old version also read from the module somewhere, every name of the old
    version (a binding the change adds cannot be a removed one), and every name of a module that is not in both
    slices or that can bind names its symbol table does not show.  `modules` maps a module of the new version to the
    module of the old version it is compared with (a definition moved to another module: its new module and its
    old one); every other module is compared with the module of the same name."""
    renamed = renamed or {}
    modules = modules or {}
    injected = set().union(*(attribute_stores(m) for m in new_slicer.modules.values()))
    for name, info in new_world["modules"].items():
        candidates = {n for n in set(info.get("never_bound", ())) - injected
                      if not (info.get("is_package") and new_slicer.resolver.find(f"{name}.{n}") is not None)}
        old, new = old_slicer.modules.get(modules.get(name, name)), new_slicer.modules.get(name)
        if not candidates or old is None or new is None or old.table is None or new.table is None:
            continue
        old_top = top_bindings(old)
        old_local, old_reads = scope_names(old.table)
        old_read = set().union(*old_reads.values())
        new_reads = scope_names(new.table)[1]

        def removed_locally(n):
            for scope, names in new_reads.items():
                if n in names and scope:
                    scope = (renamed.get(scope[0], scope[0]),) + scope[1:]
                    if any(n in old_local.get(scope[:k], ()) for k in range(len(scope), 0, -1)):
                        return True
            return False

        undefined = sorted(n for n in candidates if n in old_top or (n not in old_read and removed_locally(n)))
        if undefined:
            info["undefined"] = undefined


def spec_classes(specs):
    """(module, top-level name) of every class and enumeration the input specs build (see strategies)."""
    out = set()
    stack = list(specs)
    while stack:
        spec = stack.pop()
        if isinstance(spec, dict):
            if spec.get("t") in ("class", "enum") and spec.get("module") and spec.get("qualname"):
                out.add((spec["module"], spec["qualname"].split(".")[0]))
            stack.extend(v for v in spec.values() if isinstance(v, (dict, list)))
        elif isinstance(spec, list):
            stack.extend(spec)
    return sorted(out)


def lookup_target(module, qualname, path, constructor=False):
    """The target a moved definition's callers reach: `qualname` looked up in the module `module` (see
    runtime.caller_lookup); a constructor's target is its class."""
    if constructor:
        return {"kind": "function", "module": module, "qualname": split_method(qualname)[0], "path": path, "lookup": "caller"}
    if "." in qualname:
        cls, name, accessor = split_method(qualname)
        name = mangled(cls, name)
        out = {"kind": "method", "module": module, "qualname": f"{cls}.{name}" + (f".{accessor}" if accessor else ""),
               "class": cls, "name": name, "path": path, "lookup": "caller"}
        if accessor:
            out["accessor"] = accessor
        return out
    return {"kind": "function", "module": module, "qualname": qualname, "path": path, "lookup": "caller"}


def definition_info(node, provided, qualname):
    """What runtime.moved_problem checks of the definition the target must reach: the top-level name the lookup
    module gives (provided), the definition's top-level name in its own module, its lines, and for a method its
    member path in the class."""
    top = qualname.partition(".")[0]
    info = {"provided": provided, "name": top, "line": node.lineno, "first": functions.span(node)[0],
            "decorated": bool(getattr(node, "decorator_list", None))}
    if "." in qualname:
        cls, method, accessor = split_method(qualname)
        info["member"] = ".".join(cls.split(".")[1:] + [mangled(cls, method)])
        if accessor:
            info["accessor"] = accessor
    return info


def moved_names(change):
    """The module names, file paths, file names and stems that differ between where the change's moved definitions
    were and where they are (moves.pair: "places"), which the comparison reads as one (child.set_moved_names)."""
    def stem(path):
        name = path.rpartition("/")[2]
        return name[:-3] if name.endswith(".py") else name
    names = set()
    for old_module, new_module, old_path, new_path in change.get("places", ()):
        for a, b in ((old_module, new_module), (old_path, new_path), (old_path.rpartition("/")[2], new_path.rpartition("/")[2]),
                     (stem(old_path), stem(new_path)), (old_module.rpartition(".")[2], new_module.rpartition(".")[2])):
            if a and b and a != b:
                names.update((a, b))
    return sorted(names)


def whole_problem(world, side):
    """Why a whole slice (slicer.Slicer, whole=True) cannot stand for the modules a caller imports, or None."""
    for note in world.get("notes", ()):
        if note.get("kind") == "syntax_error":
            return f"the {side} version's {note['module']} cannot be parsed ({note['error']}), so it cannot be loaded whole"
    return None


def moved_side(old_tree, new_tree, path, change, old_module, specs, constructor=None):
    """(old world, new world, old target, new target, old slicer, new slicer) for a definition moved to another module
    (status "moved", see moves.pair), or (None, reason).

    Each version is loaded as a caller's import loads it, not sliced on one name: the module the old name is looked
    up in, with its package initializers and every repository module it imports (slicer.Slicer, whole=True), and
    the target is what that name gives there (runtime.caller_lookup).  The module is the old module, by name, or the
    package above it that re-exported the definition (change["through"]) in both versions; for a definition no module
    still provides (moved_via "definition only"), the old module in the old version and the definition's new module
    in the new one.  The definition's own module is taken in as well, and so are the modules of the classes the
    inputs build (a class that left its module is built from where the new version has it: change["aliases"]).
    child.Search.setup refuses the pair when a version does not load whole (a statement fails, a decorator is left
    out, a stand-in is used while loading) and checks that the lookup reaches the definition whose lines are
    watched (runtime.moved_problem).  The module state compared is the lookup module's, in both versions; in the new
    one also that of the definition's module where the lookup module forwards names to it (a module __getattr__),
    or, for a definition no module provides, the old module's where the new version still loads it."""
    to, through = change["moved_to"], change.get("through")
    old_q, new_q = change["qualname"], to["qualname"]
    old_top, new_top = old_q.partition(".")[0], new_q.partition(".")[0]
    old_resolver, new_resolver = Resolver(old_tree, path), Resolver(new_tree, to["path"])
    defined_in = new_resolver.place(to["path"])[1]
    if (new_resolver.find(defined_in) or (None,))[0] != to["path"]:
        return None, f"moved to {to['path']}, whose module name the checker cannot tell"
    if through:
        home = through["module"]
        old_found = old_resolver.find(home)
        if old_found is None or not old_found[0].endswith(".py"):
            return None, f"the old version has no file for {home}, through which callers reach the moved definition"
        old_entry, new_entry = old_found[0], through["path"]
        old_lookup, new_lookup = (home, old_q), (home, f"{through['name']}{new_q[len(new_top):]}")
    else:
        old_entry, new_entry = path, to["path"]
        old_lookup, new_lookup = (old_module, old_q), (defined_in, new_q)
    known = {}
    for old_path, old_name, new_path, new_name, through_package in change.get("aliases", ()):
        known[(old_resolver.place(old_path)[1], old_name)] = (new_resolver.place(new_path)[1], new_name)
    aliases, old_classes, new_classes = [], [], []
    for module, name in spec_classes(specs):
        old_classes.append(module)
        if (module, name) in known:
            new_module, new_name = known[(module, name)]
            aliases.append([module, name, new_module, new_name])
            module = new_module
        new_classes.append(module)
    old_slicer = Slicer(old_tree, old_entry, whole=True)
    old_slicer.slice(old_entry, ["*"], [(m, "*") for m in [old_module] + old_classes if old_resolver.find(m)])
    new_slicer = Slicer(new_tree, new_entry, whole=True)
    new_slicer.slice(new_entry, ["*"], [(m, "*") for m in [defined_in] + new_classes if new_resolver.find(m)])
    if old_slicer.origin_name != old_lookup[0] or new_slicer.origin_name != new_lookup[0]:
        return None, f"the checker cannot tell the module name of {old_entry if old_slicer.origin_name != old_lookup[0] else new_entry}"
    old_world, new_world = old_slicer.world(old_q), new_slicer.world(new_q)
    for world, side in ((old_world, "old"), (new_world, "new")):
        problem = whole_problem(world, side)
        if problem:
            return None, problem
    # The modules whose data the new version's callers see besides the lookup module's (see runtime.state_module):
    # the definition's own, when the lookup module forwards names to it through a module __getattr__; for a
    # definition no module provides, the old module, where the new version still loads it (loaded before the calls,
    # so that what a call changes there is seen from the start).  The home module is the one whose classes an
    # exception or a result is checked against (runtime.home_names): the module callers import from.
    behind, new_preload = [], [new_lookup[0]]
    if through and forwards(new_tree, new_resolver, through["module"]):
        behind = [defined_in]
    elif not through and old_module in new_world["modules"]:
        behind = [old_module]
        new_preload.append(old_module)
    old_world.update(whole=True, home=old_lookup[0], preload=list(dict.fromkeys([old_lookup[0]] + old_classes)))
    new_world.update(whole=True, home=new_lookup[0] if through else (old_module if behind else None),
                     preload=list(dict.fromkeys(new_preload + new_classes)))
    if aliases:
        new_world["aliases"] = aliases
    target_old = lookup_target(old_lookup[0], old_lookup[1], path, constructor is not None)
    target_old.update(defined_in=old_module, moved=definition_info(change["old"], old_top, old_q))
    target_new = lookup_target(new_lookup[0], new_lookup[1], to["path"], constructor is not None)
    target_new.update(defined_in=defined_in, moved=definition_info(change["new"], new_lookup[1].partition(".")[0], new_q),
                      moved_names=moved_names(change))
    if behind:
        target_new["behind"] = behind
    return old_world, new_world, target_old, target_new, old_slicer, new_slicer


LOCATION = {"__file__", "__package__", "__path__", "__spec__", "__cached__", "__loader__"}   # what a module knows of where it is


def location_read(slicer, names, other_tree):
    """(path, line, what) of the first place where the slice's code of a module that moved reads where it is, or None.
    The modules looked at are `names` (the moved definition's own module) and those whose file the other version does
    not have; what counts is a read of __file__, __package__, __path__, __spec__, __cached__, __loader__ or
    co_filename, and a part of the module's name (__name__ indexed, or a method called on it, such as split)."""
    for name, module in sorted(slicer.modules.items()):
        if name not in names and other_tree.read(module.path) is not None:
            continue
        for index in sorted(slicer.selected.get(name, ())):
            statement = module.statements[index]
            parents = {child: node for node in ast.walk(statement) for child in ast.iter_child_nodes(node)}
            for node in ast.walk(statement):
                if isinstance(node, ast.Name) and node.id in LOCATION:
                    return module.path, node.lineno, node.id
                if isinstance(node, ast.Attribute) and node.attr in LOCATION | {"co_filename"}:
                    return module.path, node.lineno, node.attr
                if isinstance(node, ast.Name) and node.id == "__name__" and isinstance(parents.get(node), (ast.Attribute, ast.Subscript)):
                    return module.path, node.lineno, "a part of __name__"
    return None


def forwards(tree, resolver, module):
    """Whether a repository module defines a module-level __getattr__ (PEP 562)."""
    found = resolver.find(module)
    source = tree.read(found[0]) if found and found[0].endswith(".py") else None
    try:
        body = ast.parse(source).body if source else []
    except (SyntaxError, ValueError, RecursionError):
        return False
    return any(isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name == "__getattr__" for s in body)


def build_job(old_tree, new_tree, path, change, budget=None, sources=(), real_packages=REAL_PACKAGES, extra_paths=()):
    """The sandbox job for one changed function, or (None, reason) when it cannot be run.  A definition moved to
    another module (status "moved") is compared with the definition it moved to, through the module that still
    provides its name, if any (see moved_side)."""
    old_q = change["qualname"]
    new_q = change.get("new_qualname") or old_q
    moved = change.get("status") == "moved"
    o, n = change["old"], change["new"]
    if isinstance(o, ast.AsyncFunctionDef) or isinstance(n, ast.AsyncFunctionDef):
        return None, "async function (not run)"
    names_o, names_n = decorator_names(o), decorator_names(n)
    if {"property", "cached_property"} & (names_o ^ names_n) or {"staticmethod", "classmethod"} & (names_o ^ names_n):
        return None, "changed between method kinds"
    ok, why = functions.compatible(o, n)
    if not ok:
        return None, f"signature changed: {why}"
    old_slicer = Slicer(old_tree, path).slice(path, [old_q.split(".")[0]])
    old_world = old_slicer.world(old_q)
    if not moved:
        new_slicer = Slicer(new_tree, path).slice(path, [new_q.split(".")[0]])
        new_world = new_slicer.world(new_q)
        mark_undefined(old_slicer, new_slicer, new_world,
                       {new_q.split('.')[0]: old_q.split('.')[0]} if new_q.split('.')[0] != old_q.split('.')[0] else None)
    module_name = old_world["entry"]["module"]
    context = infer.Context(module_name, old_slicer.modules[module_name].tree, old_slicer)
    is_method = "." in old_q
    params = mark_sorted(infer.function_params(o, context, method=is_method), bisected(o) | bisected(n))
    self_spec = None
    constructor = None
    if is_method and not ({"staticmethod", "classmethod"} & names_o):
        cls_name, method, accessor = split_method(old_q)
        cls_node = class_node(context, cls_name)
        if split_method(new_q)[0] != cls_name and not moved:   # (a moved class may be re-exported under its old name)
            return None, "moved to another class"
        if method in ("__init__", "__post_init__") and not accessor:
            # A changed constructor: build instances of the class in both versions and compare them.
            init = infer.constructor_params(cls_node, context) if cls_node is not None else None
            if init is None or split_method(new_q)[1:] != split_method(old_q)[1:]:
                return None, "constructor whose parameters the checker cannot build"
            constructor = cls_name
            params, is_method = init, False
        if cls_node is not None and infer.base_names(cls_node) & infer.ENUM_BASES and constructor is None:
            # a method of an enumeration: self is one of its members
            self_spec = {"t": "enum", "module": module_name, "qualname": cls_name}
        else:
            init = infer.constructor_params(cls_node, context) if cls_node is not None else None
            if init is None:
                return None, "cannot construct an instance (constructor inherited from a class the checker does not build)"
            if constructor is None:
                self_spec = {"t": "class", "module": module_name, "qualname": cls_name, "params": init}
    if {"property", "cached_property"} & names_o:
        params = []
    if moved:
        specs = [p.get("spec") for p in params] + ([self_spec] if self_spec else [])
        side = moved_side(old_tree, new_tree, path, change, module_name, specs, constructor)
        if side[0] is None:
            return None, side[1]
        old_world, new_world, target_old, target_new, old_whole, new_whole = side
        to = change["moved_to"]
        defined_in = target_new["defined_in"]
        # The definition's own code and what it reads (a slice on its name in each version: what the inputs are
        # inferred from, and the seeds): where a moved module is changes with the move, so code that reads it (a path
        # next to its own file, the package it is in) gives other values for that reason alone, which is not what
        # the change did to the definition.
        new_slicer = Slicer(new_tree, to["path"]).slice(to["path"], [to["qualname"].split(".")[0]])
        for slicer, names, other in ((old_slicer, {module_name}, new_tree), (new_slicer, {defined_in}, old_tree)):
            read = location_read(slicer, names, other)
            if read is not None:
                return None, (f"the moved definition's code reads {read[2]} ({read[0]}, line {read[1]}), which changes with "
                              "where its module is: not compared")
        renamed = {new_q.split(".")[0]: old_q.split(".")[0]} if new_q.split(".")[0] != old_q.split(".")[0] else None
        mark_undefined(old_whole, new_whole, new_world, renamed, {defined_in: module_name} if defined_in != module_name else None)
        new_module = defined_in
    else:
        target_old = target(old_world, constructor or old_q)
        target_new = target(new_world, constructor or new_q)
        new_module = new_world["entry"]["module"]
    explicit = infer.call_sites(sources, constructor or old_q) if not is_method else []
    job = {
        "old": old_world, "new": new_world,
        "target_old": target_old, "target_new": target_new,
        "params": params, "self": self_spec,
        "seeds": infer.seeds(o, n, *slice_statements(old_slicer, module_name), *slice_statements(new_slicer, new_module)),
        "explicit": explicit,
        "changed_lines": {"old": change.get("changed_old", []), "new": change.get("changed_new", [])},
        "signature_lines": {"old": once_lines(o), "new": once_lines(n)},
        "budget": dict(DEFAULT_BUDGET, **(budget or {})),
        "real_packages": [] if real_packages == INSTALLED else list(real_packages),
        "hash_seed": 0,
    }
    if real_packages == INSTALLED:
        job["packages"] = INSTALLED
        new_entry = new_world["entry"]["path"]   # (another file for a moved definition)
        job["repo_tops"] = sorted(repo_top_names(old_tree, path) | repo_top_names(new_tree, new_entry))
        job["sys_path"] = list(extra_paths)
    return job, None


def slice_statements(slicer, module_name):
    """Top-level statements of the entry module that the slice keeps (helpers, constants, tables)."""
    module = slicer.modules.get(module_name)
    if module is None:
        return []
    return [module.statements[i] for i in sorted(slicer.selected.get(module_name, ()))]


def evidence(params):
    sources = sorted({p.get("source", "none") for p in params if p.get("kind") not in ("var_pos", "var_kw")})
    return sources


def not_reproduced(runs, expected, klass=None):
    """Why the confirmation runs did not confirm a counterexample, as specifically as they say."""
    if runs and all(r.get("ran") and r.get("tier") == "excluded" and r.get("class") == "sandbox" for r in runs):
        return ("the confirmation runs were set aside: in them the code tried something the sandbox refuses "
                "(writing a file, opening a socket or a database, starting a process)")
    if not any(r.get("ran") for r in runs):
        return "the confirmation runs did not finish (" + "; ".join(sorted({str(r.get("reason")) for r in runs})) + ")"
    seen = sorted({f"{r.get('tier')}: {r.get('class')}" if r.get("class") else str(r.get("tier")) for r in runs if r.get("ran")})
    wanted = f"{expected}: {klass}" if klass else expected
    return f"counterexample did not reproduce in a fresh process (expected {wanted[:200]}; the fresh runs saw {'; '.join(seen)[:200]})"


def confirm_by_script(job, result, claim, sandboxed):
    """(repro record, runs): the counterexample's repro script, run twice in fresh processes (hash seeds 0 and 1)."""
    script = repro.script(job, result, claim)
    runs = [sandbox.run_script(script, seconds=60, hash_seed=seed, drop=sandboxed, path=job.get("sys_path", ()))
            for seed in (0, 1)]
    expected = result["counterexample"].get("difference", "strong")
    klass = result["counterexample"].get("class")
    record = {
        "script": script,
        "sha256": repro.digest(script),
        "runs": [{k: r.get(k) for k in ("ran", "tier", "class", "reason", "old", "new")} for r in runs],
        # The same kind of difference, not only the same tier: a hang must not come back as a value.
        "reproduced": all(r.get("ran") and r.get("tier") == expected and r.get("class") == klass for r in runs),
    }
    return record, runs


def finished_given_time(counterexample, runs):
    """What both script runs saw, if the search saw the new version run past its time limit and the script's
    runs, given 10 seconds a call, saw it finish with the same strong difference of another kind; else None."""
    if not counterexample.get("hang") or len(runs) < 2 or not all(r.get("ran") and r.get("tier") == "strong" for r in runs):
        return None
    first = runs[0]
    if first.get("class") == counterexample.get("class") or (first.get("new") or {}).get("kind") == "timeout":
        return None
    if any((r.get("class"), r.get("old"), r.get("new")) != (first.get("class"), first.get("old"), first.get("new")) for r in runs):
        return None
    return first


def depth_dependent_by_script(job, result, claim, sandboxed, seen):
    """For a counterexample only the repro script's runs saw finish (see finished_given_time), the check the
    search makes on its own (child.Search.depth_dependent): whether the script's run changes when its calls
    have DEPTH_SHIFT frames less recursion headroom.  A run that does not finish counts as a change."""
    script = repro.script(job, result, claim, headroom_shift=repro.DEPTH_SHIFT)
    run = sandbox.run_script(script, seconds=60, hash_seed=0, drop=sandboxed, path=job.get("sys_path", ()))
    return not run.get("ran") or any(run.get(k) != seen.get(k) for k in ("tier", "class", "old", "new"))


def check_change(old_tree, new_tree, path, change, budget=None, sources=(), claim="", sandboxed=True,
                 confirm=True, real_packages=REAL_PACKAGES, extra_paths=()):
    started = time.monotonic()
    base = {"path": path, "qualname": change["qualname"], "new_qualname": change.get("new_qualname"),
            "change": change["status"], "changed_lines": {"old": change.get("changed_old", []), "new": change.get("changed_new", [])}}
    if change.get("via"):
        base["via"] = change["via"]
    base.update(moved_fields(change))
    try:
        job, reason = build_job(old_tree, new_tree, path, change, budget, sources, real_packages, extra_paths)
    except RecursionError:
        job, reason = None, "slicing recursion limit"
    if job is None:
        return dict(base, status="unknown", reason=reason, seconds=round(time.monotonic() - started, 3))
    job["sandbox"] = sandboxed
    seconds = job["budget"]["seconds"]
    result = sandbox.run_job(job, seconds=seconds * 3 + 40, drop=sandboxed)
    result.update(base)
    result["inputs_from"] = evidence(job["params"])
    result["slice"] = {"old_modules": len(job["old"]["modules"]), "new_modules": len(job["new"]["modules"]),
                       "old_statements": sum(m["statements"] for m in job["old"]["modules"].values()),
                       "new_statements": sum(m["statements"] for m in job["new"]["modules"].values())}
    if result.get("status") == "counterexample" and confirm:
        result["repro"], runs = confirm_by_script(job, result, claim, sandboxed)
        counterexample = result["counterexample"]
        finished = finished_given_time(counterexample, runs)
        if finished is not None:
            # The search's limit cut a call short that, given the confirmation runs' 10 seconds, finished, and
            # differs: a slow first call (a table built on first use), not a hang.  The difference is the one
            # the script shows, and the script is made again for it, and run again.
            limit = job["budget"].get("call_timeout", 1.0)
            counterexample.update({"class": finished["class"], "hang": False, "old": finished["old"], "new": finished["new"],
                                   "slow": f"the new version ran past the search's limit ({limit:g}s a call) on this input; "
                                           "given 10 seconds it finished"})
            result["repro"], runs = confirm_by_script(job, result, claim, sandboxed)
            if result["repro"]["reproduced"]:   # the search could not check this one: its call had not finished
                counterexample["depth_dependent"] = depth_dependent_by_script(job, result, claim, sandboxed, runs[0])
        if not result["repro"]["reproduced"]:
            result["status"] = "unknown"
            result["reason"] = not_reproduced(runs, counterexample.get("difference", "strong"), counterexample.get("class"))
    if result.get("status") == "counterexample":
        tier, caveats, label = grade(result["counterexample"], provenance(job["params"], job.get("self")), change.get("old"),
                                     (result.get("repro") or {}).get("runs", ()),
                                     [p.get("spec") for p in job["params"]] + [p.get("spec") for p in (job.get("self") or {}).get("params", [])],
                                     job["budget"].get("call_timeout", 1.0),
                                     sorted({n for info in job["new"]["modules"].values() for n in info.get("undefined", ())}))
        result["tier"] = tier
        result["caveats"] = caveats
        result["counterexample"]["provenance"] = label
    result["seconds"] = round(time.monotonic() - started, 3)
    return result


def moved_fields(change):
    """The fields a result row of a moved definition carries: where it was and where it went, and how the old module
    (or a package above it) still provides its name ("definition only": nothing does)."""
    if change.get("status") != "moved":
        return {}
    return {"moved_from": dict(change["moved_from"]), "moved_to": dict(change["moved_to"]), "moved_via": change.get("moved_via")}


COMPARED = ("modified", "renamed", "affected", "moved")


def check_file(old_tree, new_tree, path, budget=None, sources=(), claim="", sandboxed=True, real_packages=REAL_PACKAGES,
               extra_paths=(), changes=None):
    """Results for every changed definition in one file.  `changes`: its rows from moves.plan, with definitions moved to
    or from other files paired (default: functions.changes of the file alone, as when it is the only file)."""
    old_source, new_source = old_tree.read(path), new_tree.read(path)
    if old_source is None or new_source is None:
        added = old_source is None
        out = [{"path": path, "status": "skipped", "change": "file added" if added else "file deleted",
                "reason": "file added: nothing to compare it with" if added else "file deleted"}]
        if changes:   # a deleted file's definitions that moved to another file, or were refused with a reason
            out += check_rows(old_tree, new_tree, path, changes, budget, sources, claim, sandboxed, real_packages, extra_paths)
        return out
    if changes is None:
        changes = functions.changes(old_source, new_source)
    return check_rows(old_tree, new_tree, path, changes, budget, sources or (old_source, new_source), claim, sandboxed,
                      real_packages, extra_paths)


def check_rows(old_tree, new_tree, path, changes, budget, sources, claim, sandboxed, real_packages, extra_paths):
    out = []
    for change in changes:
        if change["status"] == "uncovered":
            out.append({"path": path, "qualname": change.get("qualname"), "change": "uncovered", "status": "not_compared",
                        "reason": change.get("reason")})
            continue
        if change["status"] in COMPARED:
            own = sources
            if change["status"] == "moved":   # call sites of a moved definition: in its old file and its new one as well
                own = tuple(sources) + tuple(t.read(p) or "" for t, p in ((old_tree, path), (new_tree, change["moved_to"]["path"])))
            out.append(check_change(old_tree, new_tree, path, change, budget, own, claim, sandboxed,
                                    real_packages=real_packages, extra_paths=extra_paths))
        else:
            out.append({"path": path, "qualname": change.get("qualname"), "change": change["status"], "status": "not_compared",
                        "reason": change.get("reason") or change["status"]})
    return out


def check_files(old_tree, new_tree, changed, budget=None, sources=(), claim="", sandboxed=True, real_packages=REAL_PACKAGES,
                extra_paths=(), only=None):
    """Results for every changed definition of the change's Python files, with definitions moved from one file to
    another compared as such (moves.plan).  `changed`: [(status, path)], "M", "A" or "D"; `only`: the paths to report
    (default: all of them; the pairing still looks at every changed file)."""
    rows = moves.plan(old_tree, new_tree, changed)
    out = []
    for status, path in changed:
        if not path.endswith(".py") or (only is not None and path not in only):
            continue
        out += check_file(old_tree, new_tree, path, budget, sources, claim, sandboxed, real_packages, extra_paths,
                          changes=rows.get(path, [] if status != "M" else None))
    return out
