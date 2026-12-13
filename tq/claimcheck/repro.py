"""Standalone repro scripts: one file, standard library only, that shows a counterexample.

The script carries the two slices (old and new code), the input, and the
checker's own loader.  Running it re-executes both versions on the input and
prints what each did.  Its exit status is 1 when they differ.
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
EMBEDDED = ("stubs", "astutil", "runtime", "child")

TEMPLATE = '''#!/usr/bin/env python3
"""Claim Check counterexample (Mainprise).

Claim checked: {claim}
Function:      {path} :: {qualname}
Call:          {call}
Old version:   {old}
New version:   {new}

Run:  python3 {filename}
Needs Python 3.10 or later and nothing else.  The two versions of the code are
the dependency slices below; packages the checker did not have are stand-ins
that refuse to be used, so the run cannot depend on them.
Exit status 1 means the two versions behave differently on this input.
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
EXPECTED = json.loads({expected!r})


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


def build_input(runtime, world, target):
    import datetime, decimal, fractions, pathlib, uuid
    namespace = {{"types": types, "datetime": datetime, "decimal": decimal, "fractions": fractions,
                 "pathlib": pathlib, "uuid": uuid, "float": float, "frozenset": frozenset, "set": set, "list": list}}
    module = world.load(target["module"])
    for key, value in vars(module).items():
        if isinstance(value, type):
            namespace.setdefault(key, value)
    evaluate = lambda text: eval(text, dict(namespace))
    return {{"args": [evaluate(a) for a in INPUT["args"]],
            "kwargs": {{k: evaluate(v) for k, v in INPUT["kwargs"].items()}},
            "self": evaluate(INPUT["self"]) if INPUT.get("self") else None}}


def main():
    cc = checker()
    old_world = cc.runtime.World(OLD, "old")
    new_world = cc.runtime.World(NEW, "new")
    control = cc.runtime.World(OLD, "ctl")   # the old version again, to show it repeats itself
    targets = {{"old": TARGET_OLD, "new": TARGET_NEW}}
    make = lambda world: build_input(cc.runtime, world, TARGET_OLD if world is not new_world else TARGET_NEW)
    old, new, tier, kind = cc.child.judge(old_world, new_world, control, targets, make, 10.0)
    print("call:", {call!r})
    print("old version:", json.dumps(old.summary(), default=repr))
    print("new version:", json.dumps(new.summary(), default=repr))
    print("verdict:", "the versions differ (" + str(kind) + ")" if tier == "strong" else "no strong difference (" + tier + ")")
    print("CLAIMCHECK-RESULT " + json.dumps({{"tier": tier, "class": kind, "old": old.summary(), "new": new.summary()}}, default=repr))
    return 1 if tier == "strong" else 0


if __name__ == "__main__":
    sys.exit(main())
'''


def checker_sources():
    return {name: open(os.path.join(HERE, f"{name}.py"), encoding="utf-8").read() for name in EMBEDDED}


def script(job, result, claim=""):
    counterexample = result["counterexample"]
    entry = job["target_old"]
    body = TEMPLATE.format(
        claim=(claim or "behavior unchanged").replace('"""', "'''")[:300],
        path=entry["path"], qualname=entry["qualname"],
        call=counterexample["call"][:500].replace('"""', "'''"),
        old=json.dumps(counterexample["old"], default=repr)[:300].replace('"""', "'''"),
        new=json.dumps(counterexample["new"], default=repr)[:300].replace('"""', "'''"),
        filename="repro.py",
        checker=json.dumps(checker_sources()),
        old_world=json.dumps(job["old"]),
        new_world=json.dumps(job["new"]),
        target_old=json.dumps(job["target_old"]),
        target_new=json.dumps(job["target_new"]),
        input=json.dumps(counterexample["input"]),
        expected=json.dumps({"class": counterexample["class"]}),
    )
    return body


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()
