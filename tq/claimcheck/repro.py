"""Standalone repro scripts: one file that shows a counterexample, standard library only unless the
check imported installed packages for real (the script then names them).

The script carries the two slices (old and new code), the input, and the
checker's own loader.  Running it re-executes both versions on the input and
prints what each did.  Its exit status is 1 when they differ.
"""
import hashlib
import json
import os

from . import sandbox

HERE = os.path.dirname(os.path.abspath(__file__))
EMBEDDED = ("stubs", "astutil", "runtime", "child")
DEPTH_SHIFT = 40   # runtime.DEPTH_SHIFT (the engine does not import the runtime, which changes the import system)

TEMPLATE = '''#!/usr/bin/env python3
r"""Claim Check counterexample (Mainprise).

Claim checked: {claim}
Function:      {path} :: {qualname}
Call:          {call}
Old version:   {old}
New version:   {new}

Run:  python3 {filename}
{needs}
The two versions of the code are the dependency slices below; every package
the check did not run for real is a stand-in that refuses to be used, so the
run cannot depend on it.
Exit status 1 means the two versions behave differently on this input (2: a package it needs is missing).
"""
import json
import sys
import types

CHECKER = json.loads({checker!r})
OLD = json.loads({old_world!r})
NEW = json.loads({new_world!r})
TARGET_OLD = json.loads({target_old!r})
TARGET_NEW = json.loads({target_new!r})
INPUT = json.loads({input!r})
BEFORE = json.loads({before!r})   # an earlier call made first in every copy, or null
EXPECTED = json.loads({expected!r})
PACKAGES = json.loads({packages!r})   # the installed packages the check imported for real; every other one is a stand-in
UNSET = json.loads({unset!r})   # variables the check's sandbox does not set, so neither does this run


def checker():
    package = types.ModuleType("claimcheck_repro")
    package.__path__ = []
    sys.modules["claimcheck_repro"] = package
    for name in ("stubs", "astutil", "runtime", "child"):
        module = types.ModuleType("claimcheck_repro." + name)
        module.__package__ = "claimcheck_repro"
        sys.modules[module.__name__] = module
        exec(compile(CHECKER[name], "<checker " + name + ">", "exec"), module.__dict__)
        setattr(package, name, module)
    return package


def build_input(runtime, world, target, source=None):
    source = INPUT if source is None else source
    import datetime, decimal, fractions, pathlib, uuid
    import collections
    import random
    namespace = {{"types": types, "datetime": datetime, "decimal": decimal, "fractions": fractions, "collections": collections, "random": random,
                 "pathlib": pathlib, "uuid": uuid, "float": float, "frozenset": frozenset, "set": set, "list": list}}
    module = world.load(target["module"])
    for key, value in vars(module).items():
        if isinstance(value, type):
            namespace.setdefault(key, value)
    evaluate = lambda text, extra=None: eval(text, dict(namespace, **(extra or {{}})))
    instance = None
    if source.get("self"):
        # The instance is built the way the checker builds it, so that its constructor's
        # arguments are known afterwards (a method may change a list the caller passed in).
        short = target["class"].split(".")[-1]
        build = lambda *a, **k: runtime.Construct(target["module"], target["class"], a, k)
        # An enum member (Color.RED) is looked up, not built.
        extra = {{short: build}} if source["self"].startswith(short + "(") else None
        instance = evaluate(source["self"], extra)
    return {{"args": [evaluate(a) for a in source["args"]],
            "kwargs": {{k: evaluate(v) for k, v in source["kwargs"].items()}},
            "self": instance}}


def main():
    sys.setrecursionlimit(4000)   # the checker's own limit; each call under test sets its own, as in the check
    import threading
    threading.stack_size(32 << 20)   # threads the code under test starts get the stack they had in the check
    try:   # the stack the check had (child.raise_stack: 64 MB), so deep recursion through C code raises RecursionError
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        stack = 64 << 20 if hard == resource.RLIM_INFINITY else min(64 << 20, hard)
        if soft != resource.RLIM_INFINITY and soft < stack:
            resource.setrlimit(resource.RLIMIT_STACK, (stack, hard))
    except (ImportError, ValueError, OSError):
        pass
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)
    import importlib.util, os, time
    os.environ["TZ"] = "XST+3:30"   # the checker's time zone (3h30 behind UTC), so local-time differences show
    if hasattr(time, "tzset"):
        time.tzset()
    removed = [name for name in UNSET if name in os.environ]
    for name in removed:   # where to keep temporary files, caches and configuration: the check's runs had none of these
        del os.environ[name]
    if removed:
        print("note: " + ", ".join(removed) + " removed from the environment, as the check ran without them")
    for entry in os.environ.get("CLAIMCHECK_PATH", "").split(os.pathsep):   # where those packages are, if not on the path
        if entry and entry not in sys.path:
            sys.path.append(entry)
    missing = [name for name in PACKAGES if importlib.util.find_spec(name) is None]
    if missing:
        print("this script needs the installed package(s) " + ", ".join(missing) + ", which this Python cannot find")
        return 2
    import contextlib, io
    if TARGET_OLD.get("coroutine"):   # an async function: its calls run in event loops, as in the check, which loads
        import asyncio                # asyncio before its audit hook too
    cc = checker()   # first: in a confirmation run the checker's audit hook takes effect once its copy is loaded
    cc.runtime.guard_signals()   # as in the check: the time limits keep SIGALRM to themselves
    cc.runtime.pad_threads()   # and a thread the code starts has the call's recursion headroom
    cc.runtime.watch_thread_starts()   # and a thread a resource limit keeps from starting sets the run aside, as there
    cc.runtime.HEADROOM_SHIFT[0] = EXPECTED.get("headroom_shift", 0)   # (only the checker's depth check sets this)
    cc.runtime.DRAIN[0] = bool(EXPECTED.get("drain"))   # (only the checker's check of cancelled tasks sets this)
    if EXPECTED.get("monitored"):   # the check watched the code's lines in every run (see runtime.MONITOR); so do these
        cc.runtime.enable_monitoring()
    if TARGET_OLD.get("coroutine"):   # as the check does, before any module of the code under test or package loads
        cc.runtime.freeze_checker()
    for name in PACKAGES:   # imported up front, outside any call's time limit, the way the check imported them
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            imported = cc.runtime._import_first(name)
        if not imported:   # the run below then gives it a stand-in, as the check would have
            print("note: importing " + name + " failed here (" + cc.runtime.PACKAGE_FAILED.get(name, "error").split(":")[0] + ")")
    old_world = cc.runtime.World(OLD, "old", PACKAGES)
    new_world = cc.runtime.World(NEW, "new", PACKAGES)
    control = cc.runtime.World(OLD, "ctl", PACKAGES)   # the old version again, to show it repeats itself
    targets = {{"old": TARGET_OLD, "new": TARGET_NEW}}
    copies = []

    def fresh(version):   # further copies, for the probes that change a result to see what follows
        copies.append(version)
        return cc.runtime.World(OLD if version == "old" else NEW, version[0] + "x" + str(len(copies)), PACKAGES)

    if EXPECTED.get("load"):   # the counterexample is the new version failing when its module is loaded
        failures = {{}}
        for tag, world in (("old", old_world), ("new", new_world)):
            try:
                world.resolve(targets[tag]["module"], targets[tag]["qualname"])
            except Exception:
                pass
            failures[tag] = [f for f in world.failures if f.get("genuine")]
        seen = {{(f["module"], f.get("type")) for f in failures["old"]}}
        fresh = [f for f in failures["new"] if (f["module"], f.get("type")) not in seen]
        print("old version:", "loads" if not failures["old"] else json.dumps(failures["old"][:2], default=repr))
        print("new version:", json.dumps(fresh[:2] or failures["new"][:2], default=repr) if failures["new"] else "loads")
        tier = "strong" if fresh else "same"
        print("verdict: " + ("the new version fails when its module is loaded" if fresh else "both versions load"))
        print("CLAIMCHECK-RESULT " + json.dumps({{"tier": tier, "class": EXPECTED.get("class"), "old": None,
                                                 "new": fresh[:1]}}, default=repr))
        return 1 if fresh else 0
    make = lambda world: build_input(cc.runtime, world, TARGET_OLD if world.data is OLD else TARGET_NEW)
    before = None
    if BEFORE:
        before = lambda world: build_input(cc.runtime, world, TARGET_OLD if world.data is OLD else TARGET_NEW, BEFORE)
    old, new, tier, kind = cc.child.judge(old_world, new_world, control, targets, make, 10.0, fresh=fresh,
                                          repeat=EXPECTED.get("repeat", False), new_instance=EXPECTED.get("new_instance", False),
                                          before=before)
    print("call:", {call!r})
    print("old version:", json.dumps(old.summary(), default=repr))
    print("new version:", json.dumps(new.summary(), default=repr))
    if tier == "strong":
        print("verdict: the versions differ (" + str(kind) + ")")
    elif tier == "subtle":
        print("verdict: the results are equal under == but differ in another way a caller can see (" + str(kind) + ")")
    elif tier == "excluded" and "resource" in str(kind):
        print("verdict: set aside: a version ran into a resource limit here (it could not start a thread or a process, or "
              "ran out of memory or open files), which says nothing about the code; run it again with more to spare")
    else:
        print("verdict: no difference found on this input (" + tier + ")")
    print("CLAIMCHECK-RESULT " + json.dumps({{"tier": tier, "class": kind, "old": old.summary(), "new": new.summary()}}, default=repr))
    return 1 if tier in ("strong", "subtle") else 0


if __name__ == "__main__":
    status = main()
    sys.stdout.flush()
    sys.stderr.flush()
    import os
    os._exit(status)   # not sys.exit, which waits for threads: one the code left running (deadlocked) would keep the script alive
'''


def checker_sources():
    return {name: open(os.path.join(HERE, f"{name}.py"), encoding="utf-8").read() for name in EMBEDDED}


def script(job, result, claim="", headroom_shift=0, drain=False):
    """The repro script; headroom_shift: frames less recursion headroom for its calls (the checker's depth
    check, see engine.depth_dependent_by_script), drain: the tasks still pending when an async function's calls
    end get time to finish before they are cancelled (its check of cancelled tasks, see
    engine.cancel_dependent_by_script); neither in a script it publishes."""
    counterexample = result["counterexample"]
    entry = job["target_old"]
    used = (result.get("packages") or {}).get("used", [])
    body = TEMPLATE.format(
        claim=(claim or "behavior unchanged").replace('"""', "'''")[:300],
        path=entry["path"], qualname=entry["qualname"],
        call=counterexample["call"][:500].replace('"""', "'''"),
        old=json.dumps(counterexample["old"], default=repr)[:300].replace('"""', "'''"),
        new=json.dumps(counterexample["new"], default=repr)[:300].replace('"""', "'''"),
        filename=file_name(result.get("path") or entry["path"], result.get("qualname") or entry["qualname"]),
        needs=needs_line(used),
        checker=json.dumps(checker_sources()),
        old_world=json.dumps(job["old"]),
        new_world=json.dumps(job["new"]),
        target_old=json.dumps(job["target_old"]),
        target_new=json.dumps(job["target_new"]),
        input=json.dumps(counterexample["input"]),
        before=json.dumps(counterexample.get("before")),
        expected=json.dumps({"class": counterexample["class"], "repeat": bool(counterexample.get("repeat")),
                             "new_instance": bool(counterexample.get("new_instance")), "load": bool(counterexample.get("load")),
                             "monitored": bool(result.get("monitored"))}
                            | ({"headroom_shift": headroom_shift} if headroom_shift else {})
                            | ({"drain": True} if drain else {})),
        # Exactly the packages the check ran for real, so the script makes the same choices the check made
        # (a package the sandbox would not let import stays a stand-in here, even where it would import).
        packages=json.dumps(sorted(set(job.get("real_packages", [])) | set(used))),
        unset=json.dumps(sandbox.REPRO_UNSET),
    )
    return body


def file_name(path, qualname):
    """The name a repro script is saved under (the CLI's --repro-dir, the Action's artifact), which its
    own header gives in its Run line: shop/timeutil.py :: to_utc_iso -> shop_timeutil__to_utc_iso.py."""
    return f"{path.replace('/', '_').removesuffix('.py')}__{qualname.replace('.', '_')}.py"


def needs_line(used):
    """The header line that says what the script needs to run."""
    if not used:
        return "Needs Python 3.10 or later on Linux or macOS and nothing else."
    return ("Needs Python 3.10 or later on Linux or macOS and the installed package(s) the check imported for real: "
            + ", ".join(used) + ".")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()
