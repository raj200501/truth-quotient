"""Check a code change: for each changed function, look for an input on which the versions differ."""
import ast
import json
import os
import re
import sys
import time
import traceback

from . import fixture, functions, infer, repro, sandbox
from .guessed import UNKNOWN as GUESSED_UNKNOWN, attribute as attribute_guessed, caveat as guessed_caveat
from .guessed import merge as merge_guessed, note as guessed_note, table as guessed_table  # noqa: F401  (the API)
from .slicer import Module, Resolver, Slicer, absolute_module, attribute_stores, scope_names, top_bindings

DEFAULT_BUDGET = {"max_examples": 200, "seconds": 8.0, "call_timeout": 1.0}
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


def target(world, qualname, coroutine=False):
    """What the sandbox calls; coroutine=True for an `async def` function, whose coroutine a call runs to
    completion (see runtime.call_chain)."""
    module, path = world["entry"]["module"], world["entry"]["path"]
    if "." in qualname:
        cls, name, accessor = split_method(qualname)
        name = mangled(cls, name)
        qualname = f"{cls}.{name}" + (f".{accessor}" if accessor else "")
        out = {"kind": "method", "module": module, "qualname": qualname, "class": cls, "name": name, "path": path}
        if accessor:
            out["accessor"] = accessor
    else:
        out = {"kind": "function", "module": module, "qualname": qualname, "path": path}
    if coroutine:
        out["coroutine"] = True
    return out


CO_ASYNC_GENERATOR = 0x200   # inspect.CO_ASYNC_GENERATOR


def async_generator(node):
    """Whether an `async def` is an async generator (a `yield` in its own body) rather than a coroutine function, as
    Python's compiler decides it; when the definition does not compile on its own, a `yield` that belongs to it."""
    try:
        code = compile(ast.Module(body=[node], type_ignores=[]), "<definition>", "exec", dont_inherit=True)
        own = [c for c in code.co_consts if isinstance(c, type(code)) and c.co_name == node.name]
        if own:
            return bool(own[0].co_flags & CO_ASYNC_GENERATOR)
    except (SyntaxError, ValueError):
        pass
    stack = list(node.body)
    while stack:
        sub = stack.pop()
        if isinstance(sub, (ast.Yield, ast.YieldFrom)):
            return True
        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            # its body is its own; its defaults and decorators run in this function
            stack.extend(sub.args.defaults + [d for d in sub.args.kw_defaults if d is not None]
                         + getattr(sub, "decorator_list", []))
        elif isinstance(sub, ast.ClassDef):
            stack.extend(sub.bases + [k.value for k in sub.keywords] + sub.decorator_list)
        else:
            stack.extend(ast.iter_child_nodes(sub))
    return False


def async_refusal(qualname, o, n):
    """Why a definition that is `async def` in either version is not run, or None when both are coroutine
    functions the checker runs (functions and methods, static and class methods included)."""
    async_o, async_n = isinstance(o, ast.AsyncFunctionDef), isinstance(n, ast.AsyncFunctionDef)
    if not (async_o or async_n):
        return None
    if async_o != async_n:
        return "changed between a plain function and an async function (not run)"
    if async_generator(o) or async_generator(n):
        return "async generator (not run): only coroutine functions are run"
    names = decorator_names(o) | decorator_names(n)
    if {"property", "cached_property", "abstractproperty", "getter", "setter", "deleter"} & names \
            or qualname.endswith((".setter", ".deleter")):
        return "async property (not run): only coroutine functions and methods are run"
    if "." in qualname and split_method(qualname)[1] in ("__init__", "__post_init__", "__new__"):
        return "async constructor (not run): Python never awaits __init__, __post_init__ or __new__"
    return None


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


# Functions that return sets of tasks or futures, by the module they come from: asyncio.wait returns the tasks done
# and those pending as sets, asyncio.all_tasks the tasks as one, and concurrent.futures.wait the futures done and not
# done as sets.
SET_SOURCES = {"asyncio": {"wait", "all_tasks"}, "asyncio.tasks": {"wait", "all_tasks"},
               "concurrent.futures": {"wait"}, "concurrent.futures._base": {"wait"}}


def set_names(tree):
    """(names, modules) through which a module's code reaches a function of SET_SOURCES: names it imported one under
    (`from asyncio import wait`, `from concurrent.futures import wait as wait_all`), and, for each such module, the
    names it imported the module itself under (`import asyncio`, `import asyncio as aio`, `from concurrent import
    futures`).  A function of the code's own called wait() is neither."""
    names, modules = set(), {}
    if tree is None:
        return names, modules
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level:
            for alias in node.names:
                if alias.name in SET_SOURCES.get(node.module or "", ()):
                    names.add(alias.asname or alias.name)
                elif f"{node.module}.{alias.name}" in SET_SOURCES:
                    modules[alias.asname or alias.name] = f"{node.module}.{alias.name}"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in SET_SOURCES:
                    if alias.asname:
                        modules[alias.asname] = alias.name
                    else:   # `import concurrent.futures` binds concurrent; the call reads concurrent.futures.wait
                        modules[alias.name] = alias.name
    return names, modules


def _dotted(node):
    """"a.b.c" for an expression a.b.c of plain names, or None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(node.id)
    return ".".join(reversed(parts))


def iterates_set(node, sources=None):
    """Whether a function builds a set (whose iteration order Python leaves unspecified), or gets one from asyncio or
    concurrent.futures (see SET_SOURCES).  sources: set_names of its module; a bare call wait() or all_tasks() counts
    only when the module imported that name from one of them, and so does a call through a module name it imported
    one under (asyncio.wait counts without it)."""
    if node is None:
        return False
    names, modules = sources if sources is not None else (set(), {})
    modules = {"asyncio": "asyncio", **modules}
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Set, ast.SetComp)):
            return True
        if isinstance(sub, ast.Call):
            func = sub.func
            if isinstance(func, ast.Name) and (func.id in ("set", "frozenset") or func.id in names):
                return True
            if isinstance(func, ast.Attribute) and func.attr in SET_METHODS:
                return True
            if isinstance(func, ast.Attribute) and func.attr in ("wait", "all_tasks"):
                owner = _dotted(func.value)   # the module, as the call names it: asyncio, aio, concurrent.futures
                if owner is None:
                    continue
                head, _, rest = owner.partition(".")
                module = modules.get(owner) or (modules[head] + "." + rest if rest and head in modules else None)
                if module is not None and func.attr in SET_SOURCES.get(module, ()):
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


GARBAGE_CLASS = "while garbage was collected"   # in the class of a difference in what a run printed then (see child.garbage_grade)

# The classes of a difference in when an error is raised (see child.compare_outcomes): both versions reject the input.
DEFERRED = ("new raises at the call (the old version raised only while its result was read)", "the error is deferred:")


# A type name as runtime.class_label writes it: dotted identifiers (a qualname can hold "<locals>").
_DOTTED = re.compile(r"(?:[^\W\d]\w*|<\w+>)(?:\.(?:[^\W\d]\w*|<\w+>))*")


def error_name(outcome):
    """An outcome's exception, by its class's own name.  The code under test can name a class anything, as
    type("A.\\n::x", ...) does: a name that is not dotted identifiers is shown whole as a repr, so that neither a
    line break nor the part after its last dot is taken for the name."""
    error = str(outcome.get("error", ""))
    if not error or _DOTTED.fullmatch(error):
        return error.rsplit(".", 1)[-1]
    return repr(error if len(error) <= 80 else error[:77] + "...")


def exit_status(outcome):
    """The status a process exits with when an outcome's SystemExit (a subclass included) reaches the top (see
    runtime.exit_status; the summary keeps SystemExit.code as its repr, "exit_code"): None for an outcome that is
    not one."""
    if outcome.get("kind") != "raise" or ("exit_code" not in outcome and error_name(outcome) != "SystemExit"):
        return None
    try:
        code = ast.literal_eval(str(outcome.get("exit_code", "1")))
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return 1
    if code is None:
        return 0
    return int(code) if isinstance(code, int) else 1


def rejects(outcome):
    """Whether an outcome is a rejection of the input: the call ends with an exception, a SystemExit with an error
    status included (one with status 0 is a normal end)."""
    return outcome.get("kind") == "raise" and exit_status(outcome) != 0


def rejection_differs(old, new, kind):
    """What differs between two rejections, in words: the exception (and the `except` that no longer catches it),
    its message, the exit status or SystemExit.code, the printed or error output, the state after the call."""
    parts = []
    lost = kind.split(" (except ", 1)
    catch = (", which except " + lost[1].rstrip(")").replace(" no longer catches it", " no longer catches")
             .replace(" may no longer catch it", " may no longer catch")) if len(lost) == 2 else ""
    if old.get("error") != new.get("error"):
        parts.append(f"exception {error_name(old)} -> {error_name(new)}{catch}")
    elif " is no longer a " in kind:
        parts.append(kind.split(" (except ", 1)[0] + catch)
    statuses = exit_status(old), exit_status(new)
    if None not in statuses and statuses[0] != statuses[1]:
        parts.append(f"exit status {statuses[0]} -> {statuses[1]}")
    elif None not in statuses and old.get("exit_code") != new.get("exit_code"):
        parts.append(f"SystemExit.code {old.get('exit_code')} -> {new.get('exit_code')}")
    elif old.get("message") != new.get("message"):
        parts.append("message")
    for key, words in (("printed", "printed output"), ("stderr", "error output"),
                       ("printed_while_collecting", "output printed while garbage was collected"),
                       ("stderr_while_collecting", "error output written while garbage was collected")):
        if old.get(key) != new.get(key):
            parts.append(words)
    if old.get("state") != new.get("state") or old.get("after_probe") != new.get("after_probe"):
        parts.append("state after the call")
    return parts or [kind or "how it is raised"]


def rejection_caveat(counterexample):
    """The caveat of a difference between rejections, or None.  Both versions reject the input (each ends with an
    exception, or one raises at the call and the other only while its result is read): they differ only in how or
    when.  The old version rejects it and the new one does not: the new version accepts an input the old one
    rejected.  Either way the input is not one the old version handled by returning, so it is tier B, but for one
    case: the old version's own code rejected the input on purpose (a raise statement in the changed function or its
    call of sys.exit, see child.Search.raised_here) and every argument is of a kind the code declares (input_kinds
    is empty).  Then the change alters a check the old version made: it drops it, or the check now rejects in
    another way (another exception, one that lost a base class, another exit status, other output, at another
    time), and that stays tier A; a difference == does not see between the two exceptions keeps the caveat grade
    gives it ("both versions raise ...").  A new version that fails where the old one returned stays tier A."""
    if counterexample.get("hang") or counterexample.get("load"):
        return None
    kind = str(counterexample.get("class", ""))
    old, new = counterexample.get("old") or {}, counterexample.get("new") or {}
    if counterexample.get("old_raised_here") and counterexample.get("input_kinds") == []:
        return None   # a check of the changed function's own, dropped or changed
    if kind.startswith(DEFERRED[0]):
        return ("both versions reject this input; they differ only in when: the old version raised "
                f"{error_name(new) or 'its error'} only while its result was read, the new one at the call")
    if kind.startswith(DEFERRED[1]):
        return ("both versions reject this input; they differ only in when: the old version raised "
                f"{error_name(old) or 'its error'} at the call, the new one only while its result is read")
    if rejects(old) and rejects(new):
        return "both versions reject this input; they differ only in how (" + "; ".join(rejection_differs(old, new, kind)) + ")"
    if rejects(old) and new.get("kind") in ("return", "raise"):
        status = exit_status(old)
        what = error_name(old) + (f", exit status {status}" if status is not None else "")
        return f"the old version rejected this input ({what}); the new version accepts it"
    return None


INPUT_KINDS = ("not every argument's kind comes from what the code declares (a type hint the checker could use, a default "
               "value, a literal the code compares it with, an isinstance check): ")


def input_kinds_caveat(notes):
    """The one caveat for a counterexample's arguments whose kind the code does not declare (child.input_kinds)."""
    texts = [n.get("text", "") for n in notes if n.get("text")]
    shown = "; ".join(texts[:3]) + (f"; and {len(texts) - 3} more" if len(texts) > 3 else "")
    return INPUT_KINDS + shown


def refused_by_the_system(outcome):
    """Whether an outcome (a summary, see runtime.Outcome.summary) is the operating system refusing the call its
    permission (EACCES or EPERM, which Python raises as PermissionError), not the sandbox's audit hook refusing it."""
    return (isinstance(outcome, dict) and outcome.get("kind") == "raise" and outcome.get("error") == "builtins.PermissionError"
            and str(outcome.get("message", "")).startswith("[Errno"))


def grade(counterexample, provenance_label, old_node=None, seed_runs=(), params=(), call_seconds=1.0, removed=(),
          set_sources=None, guessed=None, guessed_unknown=False):
    """Tier A: the strongest evidence the checker gives.  Tier B: a reproduced difference with a caveat.  set_sources:
    set_names of the old version's module (see iterates_set).  `guessed`: the packages installed on a guess that the
    search or the confirmation runs imported ({project: [modules]}, see guessed.attribute); `guessed_unknown`: a run
    could not tell.  Either caps the tier at B: such a package came at its newest version, which may not be the one
    the project's users run."""
    caveats = []
    if removed:   # names left undefined in the new version (see mark_undefined)
        names = ", ".join(removed[:6]) + (f" and {len(removed) - 6} more" if len(removed) > 6 else "")
        it, reading = ("it", "reading it") if len(removed) == 1 else ("them", "reading one")
        caveats.append(f"the change removed the binding of {names}, which the new version still reads; the checker "
                       f"leaves {it} undefined, so {reading} raises NameError, as in plain Python unless code outside "
                       f"the module sets {it} (a package initializer, a module the checker does not load)")
    kind = str(counterexample.get("class", ""))
    old, new = counterexample.get("old", {}), counterexample.get("new", {})
    if GARBAGE_CLASS in kind:
        caveats.append("the difference is only in what the run printed while the garbage collector ran (a finalizer, "
                       "or asyncio reporting a task's error that no one retrieved), compared for the whole run as lines "
                       "in any order: when a collection runs depends on how much each version allocates, so a program "
                       "may print these lines at another time, or not at all before it exits")
    elif counterexample.get("difference") == "subtle" and not (old.get("kind") == "raise" and new.get("kind") == "raise"):
        caveats.append("the results are equal under ==; " + kind.split(": ", 1)[-1].replace(" (== holds)", ""))
    rejection = rejection_caveat(counterexample)
    if rejection:   # (a subtle difference between two exceptions is said here, once)
        caveats.append(rejection)
    elif counterexample.get("difference") == "subtle" and old.get("kind") == "raise" and new.get("kind") == "raise":
        caveats.append(f"both versions raise {error_name(old)}; " + kind.split(": ", 1)[-1].replace(" (== holds)", ""))
    if ("different order" in kind or "order of dict items" in kind) and (iterates_set(old_node, set_sources)
                                                                         or has_set_input(params)):
        caveats.append("the old version's order may come from iterating a set, which Python leaves unspecified")
    elif counterexample.get("order_unstable"):
        caveats.append("the order of the items changed when the versions ran again in other fresh copies, which lay memory "
                       "out another way: it may come from iterating a set of objects hashed by their identity (asyncio.wait "
                       "returns sets of tasks), which Python leaves unspecified")
    olds = [json.dumps(run.get("old"), sort_keys=True, default=repr) for run in seed_runs if run.get("ran")]
    if len(set(olds)) > 1:
        caveats.append("the old version's own result changes with the hash seed (set or dict ordering)")
    if counterexample.get("phase") == "explicit":
        provenance_label = "call site"
    if counterexample.get("reached_missing_code"):
        caveats.append("the run looked at a stand-in for code the checker does not have: " + ", ".join(counterexample["reached_missing_code"][:2]))
    if counterexample.get("soft_missed"):   # (see child.soft_misses)
        caveats.append("the new version looked for attributes the generated objects lack (" + ", ".join(counterexample["soft_missed"][:3])
                       + ") and used its own fallback; real objects may have them")
    if counterexample.get("cut_short"):
        caveats.append("the checker cut short a getter that ran past the time limit (" + ", ".join(counterexample["cut_short"][:2])
                       + ") in the copies the difference showed in; the code it interrupted may have left state no caller "
                         "reaches (a lock still held, a flag half set), and the difference may come from that")
    if counterexample.get("raised_in_package"):
        caveats.append("the exception came from inside the installed package " + ", ".join(counterexample["raised_in_package"][:2])
                       + ", which may need settings, files or a network that the sandbox does not provide")
    if counterexample.get("input_notes"):
        caveats.append("edge-case input (" + ", ".join(counterexample["input_notes"]) + ")")
    notes = counterexample.get("input_kinds")
    if notes is not None:   # where each argument's kind came from (child.input_kinds)
        if notes:
            caveats.append(input_kinds_caveat(notes))
        if provenance_label != "call site":
            provenance_label = ("guessed" if any(n.get("from") == "guessed" for n in notes) else
                                "inferred" if notes else "declared")
    elif provenance_label == "guessed":
        caveats.append("the input's types were guessed (no type hints, defaults or telling use)")
    elif provenance_label == "inferred" and not counterexample.get("load"):
        caveats.append(INPUT_KINDS + "the input's kinds were inferred from how the code uses its parameters or from their names")
    if new.get("kind") == "raise" and new.get("error") in ("builtins.RecursionError", "RecursionError") \
            and new.get("raised_by") != "raise statement":
        caveats.append("the new version hit the recursion limit")
    if counterexample.get("depth_dependent"):
        caveats.append("the result depends on how deep the stack lets the code recurse (it changed when the call had 40 "
                       "frames less room): the checker's own frames, as well as the code's, can make such a difference")
    cancelled = counterexample.get("cancel_dependent")
    if cancelled:
        effect = {"went away": "made the difference go away", "changed": "changed the difference"}.get(
            cancelled, "changed the difference or made it go away")
        caveats.append("the difference depends on tasks still pending when the call ended being cancelled, as asyncio.run "
                       f"cancels them: given time to finish first, they {effect}")
    elif counterexample.get("cancel_unchecked"):
        caveats.append("whether the difference depends on tasks still pending at the end could not be checked: letting "
                       "them finish " + counterexample["cancel_unchecked"])
    if counterexample.get("hang"):   # set by the checker from the outcomes (see child.ran_past_limit), whatever the class says
        caveats.append(f"the new version ran past the time limit ({call_seconds:g} second{'' if call_seconds == 1 else 's'} "
                       "per call in the search, 10 in the confirmation runs): it hangs, or is far slower, on this input")
    if any(refused_by_the_system(counterexample.get(side)) for side in ("old", "new")):
        caveats.append("a version was refused by the operating system (PermissionError): the check ran the code as an "
                       "unprivileged user, and with other privileges (as root, say) the difference may not show")
    if counterexample.get("fixture_elsewhere") is False:
        caveats.append("it depends on where the checker's sample folder is or its permissions: with a copy of the folder at "
                       "another place, with the permissions a repro script gives its own copy (the input's paths moved "
                       "there, as a script run elsewhere moves them), the difference did not come back")
    elif "fixture_elsewhere" in counterexample and counterexample["fixture_elsewhere"] is None:
        caveats.append("it may depend on where the checker's sample folder is or its permissions: the checker could not "
                       "make a second copy of the folder at another place to try it there")
    if counterexample.get("refused_while_loading"):
        caveats.append("the sandbox refused something while loading one version's code (" + counterexample["refused_while_loading"][0]
                       + "), so that version may not be in the state it would be in outside the sandbox")
    if guessed:
        caveats.append(guessed_caveat(guessed))
    elif guessed_unknown:
        caveats.append(GUESSED_UNKNOWN)
    return ("A" if not caveats else "B"), caveats, provenance_label


def mark_undefined(old_slicer, new_slicer, new_world, renamed=None):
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
    slices or that can bind names its symbol table does not show."""
    renamed = renamed or {}
    injected = set().union(*(attribute_stores(m) for m in new_slicer.modules.values()))
    for name, info in new_world["modules"].items():
        candidates = {n for n in set(info.get("never_bound", ())) - injected
                      if not (info.get("is_package") and new_slicer.resolver.find(f"{name}.{n}") is not None)}
        old, new = old_slicer.modules.get(name), new_slicer.modules.get(name)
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


def build_job(old_tree, new_tree, path, change, budget=None, sources=(), real_packages=REAL_PACKAGES, extra_paths=()):
    """The sandbox job for one changed function, or (None, reason) when it cannot be run."""
    old_q = change["qualname"]
    new_q = change.get("new_qualname") or old_q
    o, n = change["old"], change["new"]
    refused = async_refusal(old_q, o, n)
    if refused:
        return None, refused
    coroutine = isinstance(o, ast.AsyncFunctionDef)
    names_o, names_n = decorator_names(o), decorator_names(n)
    if {"property", "cached_property"} & (names_o ^ names_n) or {"staticmethod", "classmethod"} & (names_o ^ names_n):
        return None, "changed between method kinds"
    ok, why = functions.compatible(o, n)
    if not ok:
        return None, f"signature changed: {why}"
    old_slicer = Slicer(old_tree, path).slice(path, [old_q.split(".")[0]])
    new_slicer = Slicer(new_tree, path).slice(path, [new_q.split(".")[0]])
    renamed = {new_q.split('.')[0]: old_q.split('.')[0]} if new_q.split('.')[0] != old_q.split('.')[0] else None
    old_world = old_slicer.world(old_q)
    new_world = new_slicer.world(new_q)
    mark_undefined(old_slicer, new_slicer, new_world, renamed)
    module_name = old_world["entry"]["module"]
    context = infer.Context(module_name, old_slicer.modules[module_name].tree, old_slicer)
    is_method = "." in old_q
    params = mark_sorted(infer.function_params(context.own_node(o), context, method=is_method), bisected(o) | bisected(n))
    self_spec = None
    constructor = None
    if is_method and not ({"staticmethod", "classmethod"} & names_o):
        cls_name, method, accessor = split_method(old_q)
        cls_node = class_node(context, cls_name)
        if split_method(new_q)[0] != cls_name:
            return None, "moved to another class"
        if method in ("__init__", "__post_init__") and not accessor:
            # A changed constructor: build instances of the class in both versions and compare them.
            init = infer.constructor_params(cls_node, context) if cls_node is not None else None
            if init is None or new_q != old_q:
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
    # The classes the inputs are built from must be in both slices, also those named only in annotations that
    # are never evaluated (from __future__ import annotations, string hints), which the slice does not follow.
    # A class the new version moved to another module is built where its entry module now gets it from; one a
    # version has nowhere is left to the slice as it is, and inputs built from it are set aside in that version.
    added, places, unbuilt = False, {}, []
    for version, slicer in (("old", old_slicer), ("new", new_slicer)):
        entry = new_world["entry"]["module"] if version == "new" else None
        places[version], missing, grown = keep_classes(slicer, input_classes(params, self_spec), entry)
        unbuilt += [f"the inputs need the class {name}, which the {version} version does not define there: "
                    f"inputs built from it are set aside" for name in missing]
        added = added or grown
    if added:
        old_world = old_slicer.world(old_q)
        new_world = new_slicer.world(new_q)
        mark_undefined(old_slicer, new_slicer, new_world, renamed)
    for version, world in (("old", old_world), ("new", new_world)):
        if places[version]:
            world["classes"] = places[version]   # see runtime.World.materialize
    explicit = infer.call_sites(sources, constructor or old_q) if not is_method else []
    twin = load_twin(old_slicer, new_slicer, constructor or old_q)
    job = {
        "old": old_world, "new": new_world,
        "target_old": target(old_world, constructor or old_q, coroutine),
        "target_new": target(new_world, constructor or new_q, coroutine),
        "params": params, "self": self_spec,
        "seeds": infer.seeds(o, n, *slice_statements(old_slicer, module_name), *slice_statements(new_slicer, new_world["entry"]["module"])),
        "explicit": explicit,
        "changed_lines": {"old": change.get("changed_old", []), "new": change.get("changed_new", [])},
        "signature_lines": {"old": once_lines(o), "new": once_lines(n)},
        "budget": dict(DEFAULT_BUDGET, **(budget or {})),
        "real_packages": [] if real_packages == INSTALLED else list(real_packages),
        "hash_seed": 0,
    }
    if unbuilt:
        job["notes"] = unbuilt
    if twin is not None:
        job["twin"] = twin   # see child.LoadTwin
    if real_packages == INSTALLED:
        job["packages"] = INSTALLED
        job["repo_tops"] = sorted(repo_top_names(old_tree, path) | repo_top_names(new_tree, path))
        job["sys_path"] = list(extra_paths)
    return job, None


TWIN_REACH = 300   # modules followed at most when working out what a version's program always loads (loaded_at_top)


def top_level(slicer, name):
    """(is_package, top-level statements) of a module of the version, parsed if need be and without adding it to the
    slice; None when the version has no such module.  A file Python cannot parse has no statements."""
    module = slicer.modules.get(name) or slicer.__dict__.get("peeked", {}).get(name)
    if module is not None:
        return module.is_package, module.statements
    cache = slicer.__dict__.setdefault("top_level", {})
    if name not in cache:
        found = (slicer.origin_path, slicer.origin_path.endswith("__init__.py")) if name == slicer.origin_name \
            else slicer.resolver.find(name)
        statements = []
        if found is not None and found[0].endswith(".py"):
            try:
                statements = ast.parse(slicer.tree.read(found[0]) or "").body
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                statements = []
        cache[name] = None if found is None else (found[1], statements)
    return cache[name]


def loaded_at_top(slicer, wanted=()):
    """The repository modules the version's program always loads when its entry module is imported: the entry module
    and the packages above it, and every repository module (with the packages above it) that one of those imports with
    a plain `import` or `from ... import` statement of its own top level, not inside an `if`, a `try`, a function or a
    class, followed from module to module.  The walk stops once every module in `wanted` (when given) is found, or
    after TWIN_REACH modules."""
    entry = slicer.origin_name
    found, queue = [], []

    def add(name):
        parts = name.split(".")
        for i in range(1, len(parts) + 1):
            candidate = ".".join(parts[:i])
            if candidate not in found and (candidate == entry or slicer.resolver.find(candidate) is not None):
                found.append(candidate)
                queue.append(candidate)

    add(entry)
    wanted = set(wanted)
    while queue and len(found) < TWIN_REACH and not (wanted and wanted <= set(found)):
        name = queue.pop(0)
        module = top_level(slicer, name)
        if module is None:
            continue
        is_package, statements = module
        for statement in statements:
            if isinstance(statement, ast.Import):
                for alias in statement.names:
                    add(alias.name)
            elif isinstance(statement, ast.ImportFrom):
                source = absolute_module(name, is_package, statement)
                if not source:
                    continue
                add(source)
                for alias in statement.names:
                    if alias.name != "*" and slicer.resolver.find(f"{source}.{alias.name}") is not None:
                        add(f"{source}.{alias.name}")
    return set(found)


def statement_text(statement):
    """A top-level statement's text, positions left out, for finding the same statement in the other version; None
    for one nested too deeply to read."""
    try:
        return ast.dump(statement)
    except (RecursionError, MemoryError):
        return None


def load_twin(old_slicer, new_slicer, old_q):
    """The old version's own copy of the module-level statements that the new version's slice runs and the old
    version's does not, where the old version's program runs them too: for each statement of the new slice in a module
    the old version's program always loads when its entry module is imported (loaded_at_top), the top-level statement
    of that module in the old version with the same text, unless the old slice runs it already; with what those
    statements need (their slice, in the old version).  Returns {"world": that slice, as the runner's data, "lines":
    {module: {new version's line: old version's line}}}, or None when there is no such statement.

    Each version loads only its own slice, so a statement both versions' files run when they are imported (an import at
    the top of both files, a module-level call) may run in the new version's slice alone, because only the new function
    needs what it binds.  When it fails there as its module loads (a missing settings file, which the sandbox does not
    have), the runner runs the old version's copy of it too (child.LoadTwin): where that fails in the same place with
    an error of the same type, both versions' programs fail alike when they are imported, and the failure is not a
    difference the change made.  A statement only the new version has (a new import at the top, a changed module-level
    statement) has no copy here, and its failure stays a difference; so does one whose copy runs code the change made
    (a changed function it calls), as the copy runs the old version's."""
    seeds, lines = {}, {}
    for name, chosen in new_slicer.selected.items():
        if not chosen or name not in new_slicer.modules:
            continue
        old = top_level(old_slicer, name)
        if old is None or not old[1]:
            continue
        texts = {}
        for j, statement in enumerate(old[1]):
            text = statement_text(statement)
            if text is not None:
                texts.setdefault(text, []).append(j)
        ran = old_slicer.selected.get(name, set())
        statements = new_slicer.modules[name].statements
        for i in sorted(chosen):
            text = statement_text(statements[i])
            matches = texts.get(text) if text is not None else None
            if not matches:
                continue
            j = matches.pop(0)
            if j in ran:
                continue
            seeds.setdefault(name, set()).add(j)
            lines.setdefault(name, {})[str(statements[i].lineno)] = old[1][j].lineno
    if not seeds:
        return None
    reach = loaded_at_top(old_slicer, seeds)
    seeds = {name: chosen for name, chosen in seeds.items() if name in reach}
    if not seeds:
        return None
    twin = Slicer(old_slicer.tree, old_slicer.origin_path)
    twin.origin_path = old_slicer.origin_path
    for name, chosen in seeds.items():
        module = twin.module(name)
        if module is not None and not module.error:
            twin.selected[name] |= chosen
    twin._fixpoint()
    return {"world": twin.world(old_q), "lines": {name: lines[name] for name in seeds}}


def input_classes(params, self_spec):
    """(module, qualname) of each class and enumeration the inputs are built from, nested ones included."""
    found = []

    def walk(spec, depth=0):
        if not isinstance(spec, dict) or depth > 16:
            return
        if spec.get("t") in ("class", "enum") and spec.get("module") and spec.get("qualname"):
            if (spec["module"], spec["qualname"]) not in found:
                found.append((spec["module"], spec["qualname"]))
        for param in spec.get("params") or []:
            walk(param.get("spec"), depth + 1)
        inner = spec.get("of")
        for part in inner if isinstance(inner, list) else [inner]:
            walk(part, depth + 1)
        walk(spec.get("k"), depth + 1)
        walk(spec.get("v"), depth + 1)
        for part in list((spec.get("attrs") or {}).values()) + list((spec.get("fields") or {}).values()):
            walk(part, depth + 1)

    for param in params:
        walk(param.get("spec"))
    walk(self_spec)
    return found


def keep_classes(slicer, classes, entry=None):
    """Add to a version's slice what binds each (module, qualname) class the inputs are built from in that module:
    its definition, an import, or a star import of a repository module that brings it.  For the new version
    (entry: its entry module), a class its module does not bring is looked for in the entry module the same way:
    a class moved to another module, which the entry module now imports from there, is built there.  Returns
    (places, missing, grown): places maps "module:qualname" to the [module, qualname] the version builds it from
    instead; missing, the classes found neither way, which the slice is left without (inputs built from them
    are set aside in that version, as they were before classes were kept); whether the slice grew."""
    grown, places, missing = False, {}, []
    for module_name, qualname in classes:
        top = qualname.split(".")[0]
        home = module_name
        if not brings(slicer, module_name, top):
            if entry is None or entry == module_name or not brings(slicer, entry, top):
                missing.append(f"{qualname} (module {module_name})")
                continue
            home = entry
            places[f"{module_name}:{qualname}"] = [entry, qualname]
        grown = slicer._select(slicer.module(home), top) or grown
    if grown:
        slicer._fixpoint()
    return places, missing, grown


def peek(slicer, name):
    """A module of the version (parsed if need be) without adding it to the slice; None if there is none."""
    if name in slicer.modules:
        return slicer.modules[name]
    peeked = slicer.__dict__.setdefault("peeked", {})
    if name not in peeked:
        found = (slicer.origin_path, slicer.origin_path.endswith("__init__.py")) if name == slicer.origin_name \
            else slicer.resolver.find(name)
        peeked[name] = None if found is None else \
            Module(name, found[0], found[1], slicer.tree.read(found[0]) if found[0].endswith(".py") else "")
    return peeked[name]


def brings(slicer, module_name, name, depth=0):
    """Whether a module of the version binds `name` at its top level, itself or through star imports of the
    repository's modules (followed four deep)."""
    module = peek(slicer, module_name)
    if module is None:
        return False
    if any(name in bound for bound in module.binds):
        return True
    if depth >= 4:
        return False
    for statement in module.statements:
        if isinstance(statement, ast.ImportFrom) and any(alias.name == "*" for alias in statement.names):
            source = absolute_module(module_name, module.is_package, statement)
            if source and source != module_name and brings(slicer, source, name, depth + 1):
                return True
    return False


def slice_statements(slicer, module_name):
    """Top-level statements of the entry module that the slice keeps (helpers, constants, tables)."""
    module = slicer.modules.get(module_name)
    if module is None:
        return []
    return [module.statements[i] for i in sorted(slicer.selected.get(module_name, ()))]


def parse_quietly(source):
    """The module's syntax tree, or None if it does not parse (or there is no source)."""
    try:
        return ast.parse(source) if source is not None else None
    except (SyntaxError, ValueError):
        return None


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
    if any(r.get("ran") and r.get("tier") == "excluded" and "resource" in str(r.get("class")) for r in runs):
        return ("a confirmation run was set aside: in it a version ran into a resource limit (it could not start a "
                "thread or a process, or ran out of memory or open files), which says nothing about the code")
    seen = sorted({f"{r.get('tier')}: {r.get('class')}" if r.get("class") else str(r.get("tier")) for r in runs if r.get("ran")})
    wanted = f"{expected}: {klass}" if klass else expected
    return f"counterexample did not reproduce in a fresh process (expected {wanted[:200]}; the fresh runs saw {'; '.join(seen)[:200]})"


def run_record(run):
    """What a result keeps of a confirmation run: with "layers", the operating-system layers its process had
    (sandbox.run_script), and for a run that gave no result, "stderr_tail": the end of its standard error, kept
    apart from its reason (sandbox.stderr_tail); for a check with packages installed on a guess, which of them the
    run imported ("guessed_imports", or "guessed_imports_error"; see run_script)."""
    record = {k: run.get(k) for k in ("ran", "tier", "class", "reason", "old", "new", "layers")}
    for key in ("stderr_tail", "guessed_imports", "guessed_imports_error"):
        if key in run and (run[key] or key == "guessed_imports"):
            record[key] = run[key]
    return record


def run_script(job, script, sandboxed, hash_seed=0):
    """One run of a repro script in a fresh sandboxed process (sandbox.run_script).  When the job carries the table of
    packages installed on a guess, the run gets "guessed_imports": those that the modules the script listed at its
    end came from (guessed.attribute), or "guessed_imports_error" when it listed none; the list itself is dropped."""
    run = sandbox.run_script(script, seconds=60, hash_seed=hash_seed, drop=sandboxed, path=job.get("sys_path", ()))
    modules = run.pop("modules", None)
    if job.get("guessed") and run.get("ran"):
        if isinstance(modules, dict):
            run["guessed_imports"] = attribute_guessed(modules, job["guessed"])
        else:
            run["guessed_imports_error"] = "the run could not list the modules it imported"
    return run


def confirm_by_script(job, result, claim, sandboxed):
    """(repro record, runs): the counterexample's repro script, run twice in fresh processes (hash seeds 0 and 1)."""
    script = repro.script(job, result, claim)
    runs = [run_script(job, script, sandboxed, hash_seed=seed) for seed in (0, 1)]
    expected = result["counterexample"].get("difference", "strong")
    klass = result["counterexample"].get("class")
    record = {
        "script": script,
        "sha256": repro.digest(script),
        "runs": [run_record(r) for r in runs],
        # The same kind of difference, not only the same tier: a hang must not come back as a value.
        "reproduced": all(r.get("ran") and r.get("tier") == expected and r.get("class") == klass for r in runs),
    }
    return record, runs


def confirm_elsewhere(job, result, claim, sandboxed, runs=None):
    """For a counterexample whose input names the fixture folder: whether its repro script gives the same tier and
    class again with the fixture at another place (fixture.elsewhere: a path that shares no folder name with the
    fixture's, the modes a script's own copy has), the input's paths moved there, as the script runs for another
    user or on another machine.  A difference that hangs on the folder's place (the length of a path, its text) or
    its modes does not come back there.  None when no second copy could be made; True for any other input.  The
    run is added to `runs`, when given (run_script: which packages installed on a guess it imported)."""
    counterexample = result["counterexample"]
    root = repro.names_fixture(job, counterexample)
    if root is None:
        return True
    copy = fixture.elsewhere(root)
    if copy is None:
        return None
    try:
        moved = dict(counterexample, input=fixture.moved(counterexample["input"], root, copy),
                     before=fixture.moved(counterexample.get("before"), root, copy))
        script = repro.script(dict(job, fixture=copy), dict(result, counterexample=moved), claim)
        run = run_script(job, script, sandboxed)
    finally:
        fixture.remove_copy(copy)
    if runs is not None:
        runs.append(run)
    return bool(run.get("ran") and run.get("tier") == counterexample.get("difference", "strong")
                and run.get("class") == counterexample.get("class"))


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


def depth_dependent_by_script(job, result, claim, sandboxed, seen, runs=None):
    """For a counterexample only the repro script's runs saw finish (see finished_given_time), the check the
    search makes on its own (child.Search.depth_dependent): whether the script's run changes when its calls
    have DEPTH_SHIFT frames less recursion headroom.  A run that does not finish counts as a change.  The run is
    added to `runs`, when given."""
    script = repro.script(job, result, claim, headroom_shift=repro.DEPTH_SHIFT)
    run = run_script(job, script, sandboxed)
    if runs is not None:
        runs.append(run)
    return not run.get("ran") or any(run.get(k) != seen.get(k) for k in ("tier", "class", "old", "new"))


def cancel_dependent_by_script(job, result, claim, sandboxed, seen, runs=None):
    """For a counterexample of an async function that only the repro script's runs saw finish (see finished_given_time),
    the check the search makes on its own (child.Search.cancel_dependent): (dependent, unchecked), whether the script's
    run changes when the tasks still pending at the end of its calls first get time to finish.  As there, only a run
    that gives a definite outcome counts: one that is set aside, or does not finish, leaves the question unchecked,
    with what letting the tasks finish did.  The run is added to `runs`, when given."""
    if not job["target_old"].get("coroutine"):
        return False, None
    script = repro.script(job, result, claim, drain=True)
    run = run_script(job, script, sandboxed)
    if runs is not None:
        runs.append(run)
    if not run.get("ran"):
        return False, "kept the run from finishing"
    tier, kind = run.get("tier"), run.get("class")
    if tier == "excluded":
        kind = str(kind)
        if kind == "nondeterministic":
            return False, "made the run vary"
        if "timeout" in kind:
            return False, "made a call run past the time limit"
        if "resource" in kind:
            return False, "made a version run into a resource limit"
        if kind == "sandbox":
            return False, "made the code try something the sandbox refuses"
        return False, f"left no outcome to compare ({kind})"
    if (tier, kind) == (seen.get("tier"), seen.get("class")):
        return False, None
    return ("went away" if tier == "same" else "changed"), None


def path_like(spec, depth=0):
    """Whether a spec, or one nested in it, is offered the fixture folder: a Path, or marked "pathlike" (infer)."""
    if not isinstance(spec, dict) or depth > 16:
        return False
    if spec.get("t") == "path" or spec.get("pathlike"):
        return True
    inner = spec.get("of")
    parts = (inner if isinstance(inner, list) else [inner]) + [spec.get("k"), spec.get("v")]
    parts += list((spec.get("attrs") or {}).values()) + [p.get("spec") for p in spec.get("params") or []]
    parts += list((spec.get("fields") or {}).values())
    return any(path_like(part, depth + 1) for part in parts)


def offer_fixture(job):
    """For a sandboxed check with a path-like input: make (or mend) the fixture folder and offer its paths to the
    path-like inputs (job seeds "paths", job "fixture"); (its root, its signature), or None when there is none.
    When it cannot be had, a note in job "notes" says why: the path inputs then name nothing that exists."""
    if not any(path_like(p.get("spec")) for p in job["params"]) and not path_like(job.get("self")):
        return None
    root = fixture.ensure()
    if root is None:
        job.setdefault("notes", []).append("no sample folder was offered to the path inputs, so they name no file or "
                                           f"folder that exists: {fixture.unavailable()}")
        return None
    job["seeds"]["paths"] = fixture.offered(root)
    job["fixture"] = root
    return root, fixture.signature(root)


def fixture_changed(offered):
    """Whether the fixture folder offered to a check (root, signature) changed, or was replaced, since.  (No other
    check changes it meanwhile: see "Checks in flight" in fixture.py.)"""
    root, before = offered
    return not fixture.intact(root) or fixture.signature(root) != before


def guessed_imports(job, result, runs):
    """(the packages installed on a guess that the search and the repro script's runs `runs` imported, merged
    ({project: [modules]}); why that may be incomplete, or None): each run lists the modules it holds at its end
    (child.guessed_imports, run_script).  A search that did not list them (its process gave no result: it ran out of
    time, say) or could not, or a run of the script that ran and could not, makes it incomplete."""
    found = [result.get("guessed_imports")] + [run.get("guessed_imports") for run in runs]
    errors = [result.get("guessed_imports_error")] + [run.get("guessed_imports_error") for run in runs]
    if job.get("guessed") and "guessed_imports" not in result:
        errors.append("the search did not list the modules it imported")
    return merge_guessed(*found), next((error for error in errors if error), None)


def show_ordinary(job, result, candidate, claim, sandboxed, confirm, offered, tracked, grading):
    """Show the more ordinary input the search process found for a counterexample (`candidate`, see
    child.Search.ordinary_input) in place of the smallest one, when its repro script reproduces it as the smallest
    one's did (two fresh processes, hash seeds 0 and 1: confirm_by_script, and the fixture moved elsewhere when its
    input names the folder) and it is graded with exactly the same tier, caveats and provenance.  The verdict and
    the grade are the smallest input's, worked out before this; the smallest input stays in the counterexample as
    "minimal_input" (its call, input, outcomes and its repro script's digest and runs), and result["repro"] becomes
    the shown input's.  Otherwise nothing changes but result["ordinary_input"]: "outcome" says why, "call" is the
    input that was not shown and "repro" the runs of its script, when it ran."""
    info = result["ordinary_input"]
    if candidate is None:
        return
    info["call"] = candidate["call"]
    if result.get("status") != "counterexample":
        info["outcome"] = "not shown: the check did not end with a counterexample"
        return
    if not confirm or not (result.get("repro") or {}).get("reproduced"):
        info["outcome"] = "not shown: no repro script confirmed the smallest input's counterexample"
        return
    shown = dict(result, counterexample=candidate)
    record, runs = confirm_by_script(job, shown, claim, sandboxed)
    info["repro"] = {k: record[k] for k in ("sha256", "runs", "reproduced")}
    if not record["reproduced"]:
        info["outcome"] = "not shown: its repro script did not reproduce it"
        return
    if repro.names_fixture(job, candidate):
        candidate["fixture_elsewhere"] = confirm_elsewhere(job, shown, claim, sandboxed, runs)
    if offered is not None and fixture_changed(offered):
        info["outcome"] = "not shown: the fixture folder offered to path inputs changed"
        return
    imports, incomplete = None, None
    if tracked:   # (what the search and the smallest input's runs imported, and what these runs did)
        imports, incomplete = guessed_imports(job, result, runs)
        incomplete = result.get("guessed_imports_error") or incomplete
    graded = grading(candidate, record["runs"], imports, incomplete)
    if graded != (result["tier"], result["caveats"], result["counterexample"]["provenance"]):
        info["outcome"] = "not shown: it would be graded differently (" + "; ".join(graded[1])[:300] + ")"
        return
    smallest = result["counterexample"]
    minimal = {"call": smallest["call"], "input": smallest["input"], "old": smallest["old"], "new": smallest["new"],
               "repro": {k: result["repro"][k] for k in ("sha256", "runs", "reproduced")}}
    if "fixture_elsewhere" in smallest:
        minimal["fixture_elsewhere"] = smallest["fixture_elsewhere"]
    result["counterexample"] = dict(candidate, provenance=graded[2], minimal_input=minimal)
    result["repro"] = record
    info.pop("repro")
    info.pop("call")
    info["outcome"] = "shown"
    if tracked:
        result["guessed_imports"] = imports


def check_change(old_tree, new_tree, path, change, budget=None, sources=(), claim="", sandboxed=True,
                 confirm=True, real_packages=REAL_PACKAGES, extra_paths=(), guessed=None):
    """The result for one changed definition.  `guessed`: for a check whose `extra_paths` hold packages installed on a
    guess, the table of their files (guessed.table, made once per check by whoever installed them).  The result then
    has "guessed_imports": which of them the search and the confirmation runs imported ({project: [modules]}; see
    guessed_imports), and a counterexample that imported one is graded at most tier B, with a caveat that names them
    (grade); a "no difference" result that imported one keeps its verdict and gets "guessed_note".

    Bookkeeping of time, which changes no limit and no verdict: "seconds" is the whole check; "job_seconds" the
    search's sandboxed process, from its start to its result (null when no job ran); "load_seconds" the part of it
    spent loading the modules of both versions (null when the process wrote no result)."""
    started = time.monotonic()
    base = {"path": path, "qualname": change["qualname"], "new_qualname": change.get("new_qualname"),
            "change": change["status"], "changed_lines": {"old": change.get("changed_old", []), "new": change.get("changed_new", [])}}
    if change.get("via"):
        base["via"] = change["via"]
    try:
        job, reason = build_job(old_tree, new_tree, path, change, budget, sources, real_packages, extra_paths)
    except RecursionError:
        job, reason = None, "slicing recursion limit"
    if job is None:
        return dict(base, status="unknown", reason=reason, seconds=round(time.monotonic() - started, 3), job_seconds=None,
                    load_seconds=None)
    job["sandbox"] = sandboxed
    tracked = guessed is not None and real_packages == INSTALLED
    if tracked and (guessed.get("files") or {}):
        job["guessed"] = guessed
    offered = offer_fixture(job) if sandboxed else None
    try:
        seconds = job["budget"]["seconds"]
        job["process_seconds"] = seconds * 3 + 40   # (the search process's limit: see child.Search.ordinary_skip)
        job_started = time.monotonic()
        result = sandbox.run_job(job, seconds=job["process_seconds"], drop=sandboxed)
        result["job_seconds"] = round(time.monotonic() - job_started, 3)
        result.setdefault("load_seconds", None)   # the process wrote no result
        candidate = result.pop("ordinary_candidate", None)   # a more ordinary input (see show_ordinary)
        result.update(base)
        if job.get("notes"):
            result["notes"] = list(job["notes"]) + list(result.get("notes") or [])
        if offered is not None:
            result["fixture"] = offered[0]   # (reports say what paths under it name)
        result["inputs_from"] = evidence(job["params"])
        result["slice"] = {"old_modules": len(job["old"]["modules"]), "new_modules": len(job["new"]["modules"]),
                           "old_statements": sum(m["statements"] for m in job["old"]["modules"].values()),
                           "new_statements": sum(m["statements"] for m in job["new"]["modules"].values())}
        # Every run of a repro script for this result (the confirmation, a second one after a slow first call, the
        # depth and cancellation checks, the one with the fixture moved), for which modules they imported.
        script_runs = []
        if result.get("status") == "counterexample" and confirm:
            result["repro"], runs = confirm_by_script(job, result, claim, sandboxed)
            script_runs += runs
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
                script_runs += runs
                if result["repro"]["reproduced"]:   # the search could not check this one: its call had not finished
                    counterexample["depth_dependent"] = depth_dependent_by_script(job, result, claim, sandboxed, runs[0],
                                                                                  script_runs)
                    counterexample["cancel_dependent"], counterexample["cancel_unchecked"] = cancel_dependent_by_script(
                        job, result, claim, sandboxed, runs[0], script_runs)
            if not result["repro"]["reproduced"]:
                result["status"] = "unknown"
                result["reason"] = not_reproduced(runs, counterexample.get("difference", "strong"), counterexample.get("class"))
            elif repro.names_fixture(job, counterexample):
                counterexample["fixture_elsewhere"] = confirm_elsewhere(job, result, claim, sandboxed, script_runs)
        if offered is not None and result.get("status") in ("counterexample", "no_difference") and fixture_changed(offered):
            # As root the sandbox's user cannot change the folder; without root, code can still add an entry to it
            # (os.mkfifo and os.mknod raise no audit event, see fixture.py).  Changed, the versions may have seen
            # different files, so neither a counterexample nor "no difference" would stand.
            result["status"] = "unknown"
            result["reason"] = "the fixture folder offered to path inputs changed during the check"
        imports, incomplete = None, None
        if tracked:
            imports, incomplete = guessed_imports(job, result, script_runs)
            result["guessed_imports"] = imports
            result.pop("guessed_imports_error", None)
            if incomplete:
                result["guessed_imports_error"] = incomplete
        def grading(counterexample, runs, imports, incomplete):
            return grade(counterexample, provenance(job["params"], job.get("self")), change.get("old"), runs,
                         [p.get("spec") for p in job["params"]] + [p.get("spec") for p in (job.get("self") or {}).get("params", [])],
                         job["budget"].get("call_timeout", 1.0),
                         sorted({n for info in job["new"]["modules"].values() for n in info.get("undefined", ())}),
                         set_sources=set_names(parse_quietly(old_tree.read(path))), guessed=imports,
                         guessed_unknown=bool(incomplete))
        if result.get("status") == "counterexample":
            tier, caveats, label = grading(result["counterexample"], (result.get("repro") or {}).get("runs", ()), imports, incomplete)
            result["tier"] = tier
            result["caveats"] = caveats
            result["counterexample"]["provenance"] = label
        elif result.get("status") == "no_difference" and (imports or incomplete):
            result["guessed_note"] = guessed_note(imports) if imports else GUESSED_UNKNOWN
        if "ordinary_input" in result:
            show_ordinary(job, result, candidate, claim, sandboxed, confirm, offered, tracked, grading)
    finally:
        if offered is not None:   # (see "Checks in flight" in fixture.py)
            fixture.release()
    result["seconds"] = round(time.monotonic() - started, 3)
    return result


def check_file(old_tree, new_tree, path, budget=None, sources=(), claim="", sandboxed=True, real_packages=REAL_PACKAGES,
               extra_paths=(), guessed=None):
    """Results for every changed definition in one file (`guessed`: see check_change)."""
    old_source, new_source = old_tree.read(path), new_tree.read(path)
    if old_source is None or new_source is None:
        added = old_source is None
        return [{"path": path, "status": "skipped", "change": "file added" if added else "file deleted",
                 "reason": "file added: nothing to compare it with" if added else "file deleted"}]
    out = []
    for change in functions.changes(old_source, new_source):
        if change["status"] == "uncovered":
            out.append({"path": path, "qualname": change.get("qualname"), "change": "uncovered", "status": "not_compared",
                        "reason": change.get("reason")})
            continue
        if change["status"] in ("modified", "renamed", "affected"):
            try:
                out.append(check_change(old_tree, new_tree, path, change, budget, sources or (old_source, new_source), claim,
                                        sandboxed, real_packages=real_packages, extra_paths=extra_paths, guessed=guessed))
            except Exception as error:
                # One function's failure (a result from the sandbox the checker cannot use, which the code under test
                # can forge) costs that function its result, not every other function's: it is unknown, and says why.
                traceback.print_exc(file=sys.stderr)
                out.append({"path": path, "qualname": change.get("qualname"), "new_qualname": change.get("new_qualname"),
                            "change": change["status"], "status": "unknown",
                            "reason": f"the checker failed on this function ({type(error).__name__})"})
        else:
            out.append({"path": path, "qualname": change.get("qualname"), "change": change["status"], "status": "not_compared",
                        "reason": change.get("reason") or change["status"]})
    return out
