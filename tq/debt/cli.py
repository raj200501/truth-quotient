"""tq debt: clean up old Python functions, and change only what is proved to behave the same.

  tq debt FILE.py                      find old habits, rewrite them, check and prove each rewrite, print the diff
  tq debt FILE.py --write              and change the file, for the functions that are proved
  tq debt OLD.py --against NEW.py      check and prove a rewrite that a person or an agent made

For each function: TLC, the TLA+ model checker, runs both versions on every small input and shows one on which they
differ.  CPython and rustc run the same inputs, so a mistake in the translation shows.  Then Rattle proves that the two
return the same for every input.  Covered is a small subset of Python (see docs/DEBT.md); the rest is listed, not changed.

Exit status: 0 every change is proved, 1 an input on which a change differs, 2 the tool could not run, 3 some change is
not proved or not covered."""
import argparse
import ast
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

from . import rattle, rules, tla
from .model import Module, Unsupported, constants_read, read, signature

RUNNER = """
import json, sys
given = json.load(sys.stdin)
out = []
spaces = []
for code in given["code"]:
    space = {}
    exec(code, space)
    spaces.append(space)
for args in given["inputs"]:
    row = []
    for space in spaces:
        space.update(zip(given["free"], args[given["own"]:]))
        copies = [list(a) if isinstance(a, list) else a for a in args[:given["own"]]]
        try:
            got = space[given["name"]](*copies)
            row.append(["none", None] if got is None else ["value", got])
        except IndexError:
            row.append(["IndexError", None])
        if copies != args[:given["own"]]:
            row[-1] = ["changed its arguments", None]
    out.append(row)
json.dump(out, sys.stdout)
"""


def needed(module, name):
    """The code that a function needs to run: itself, the functions it hands over to, and the constants."""
    out, todo = {}, [name]
    while todo:
        name = todo.pop()
        node = module.functions[name]
        if name not in out:
            node = ast.parse(ast.unparse(node)).body[0]
            node.args.defaults, node.returns = [], None
            for a in node.args.args:
                a.annotation = None
            out[name] = ast.unparse(node)
            todo += [n.id for n in ast.walk(node) if isinstance(n, ast.Name) and n.id in module.functions]
    return "\n".join([f"{k} = {v!r}" for k, v in module.constants.items()] + list(out.values()))


def spell(value, codes):
    """A number, or a list of them, as the strings that they stand for."""
    if isinstance(value, list):
        return [spell(v, codes) for v in value]
    return next((s for s, n in codes.items() if n == value), None) if value in codes.values() else f"other string {value}"


def spelled(function, args, codes):
    return [spell(a, codes) if p in function.strings else a for a, (p, _) in zip(args, function.params)]


def run_python(old, new, name, function, free, results, codes):
    """None if CPython gives what TLC found for both versions, or the first difference."""
    cases = [r for r in results if "forever" not in (r[1][0], r[2][0])]
    given = {"code": [needed(old, name), needed(new, name)], "name": name, "free": list(free),
             "own": len(function.params) - len(free), "inputs": [spelled(function, r[0], codes) for r in cases]}
    run = subprocess.run([sys.executable, "-I", "-c", RUNNER], input=json.dumps(given), capture_output=True, text=True, timeout=120)
    if run.returncode:
        raise RuntimeError(f"the functions did not run in Python:\n{run.stderr[-800:]}")
    for (args, *wanted), row in zip(cases, json.loads(run.stdout)):
        for want, got in zip(wanted, row):
            want = (want[0], spell(want[1], codes)) if "" in function.strings and want[0] == "value" else want
            if list(want) != got or type(want[1]) is not type(got[1]):
                return f"on {args} CPython gives {got}, the TLA+ model {list(want)}"
    return None


class Checker:
    def __init__(self, jar, prover, evidence=None):
        self.jar, self.prover, self.evidence = jar, prover, evidence

    def check(self, old, new, name):
        """{"verdict": "proved" | "different" | "not proved" | "not covered", "why", ..} for one function in two modules"""
        out = {"function": name, "assumes": []}
        try:
            if signature(old.function(name)) != signature(new.function(name)):
                raise Unsupported("the signature changed")
            mine, theirs = constants_read(old, name), constants_read(new, name)
            free = tuple(sorted(c for c in mine & theirs if type(old.constants[c]) is type(new.constants[c]) and old.constants[c] == new.constants[c]))
            codes = {}
            before, after = read(old, name, free, codes), read(new, name, free, codes)
            if before.params != after.params:
                raise Unsupported("the two versions use the parameters as different types; annotate them")
            if before.strings != after.strings:
                raise Unsupported("the two versions use strings in different places; annotate the parameters")
            if before.result != after.result:
                raise Unsupported(f"one version returns {before.result}, the other {after.result}")
            out["assumes"] = (before if before.only_equal == after.only_equal else after if before.only_equal else before).assumed + [f"nothing changes {c} from {m.constants[c]} while the program runs"
                                               for m, used in ((old, mine), (new, theirs)) for c in sorted(used - set(free))]
            found = tla.check(self.jar, before, after, [old.constants[c] for c in free])
        except Unsupported as error:
            return {**out, "verdict": "not covered", "why": str(error)}
        self.keep(name, {("Debt.tla",): found["module"], ("Debt.cfg",): found["config"]})
        difference = run_python(old, new, name, before, free, found["results"], codes)
        if difference:
            raise RuntimeError(f"{name}: the translation to TLA+ is wrong: {difference}")
        if not found["holds"]:
            call = f"{name}({', '.join(repr(v) for v in spelled(before, found['input'], codes)[:len(before.params) - len(free)])})"
            for side in ("old", "new") if "" in before.strings else ():
                if found[side][0] == "value":
                    found[side] = ("value", spell(found[side][1], codes))
            given = "".join(f", with {c} = {v}" for c, v in zip(free, found["input"][len(before.params) - len(free):]))
            result = {**out, "input": call + given, "old": tla.shown(found["old"]), "new": tla.shown(found["new"])}
            if found["old"][0] == "forever":
                return {**result, "verdict": "not covered", "why": f"the old version is {result['old']} on {call}"}
            return {**result, "verdict": "different", "why": f"{call}{given}: before {result['old']}, after {result['new']}"}
        out["bounded"] = f"the same on all {len(found['results']):,} inputs with ints from {found['ints']} and lists of up to {found['longest']}"
        crate = "tq_debt_" + hashlib.sha256(name.encode()).hexdigest()[:8]
        try:
            files, plain = rattle.crate(before, after, crate)
        except Unsupported as error:
            return {**out, "verdict": "not proved", "why": str(error)}
        self.keep(name, files)
        difference = rattle.run_rust(plain, before, found["results"])
        if difference:
            if any(r[1][0] == "IndexError" for r in found["results"]):
                return {**out, "verdict": "not proved", "why": "it raises IndexError on some inputs"}
            raise RuntimeError(f"{name}: the translation to Rattle is wrong: {difference}")
        if self.prover is None:
            return {**out, "verdict": "not proved", "why": "no Rattle given (--rattle)"}
        proved, why = self.prover.prove(files, crate)
        out["assumes"].append("ints fit in 64 bits")
        return {**out, "verdict": "proved" if proved else "not proved", "why": why}

    def keep(self, name, files):
        for parts, text in files.items() if self.evidence else ():
            path = os.path.join(self.evidence, name, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)


def mentioned_elsewhere(path, names):
    """The names that another file of the project has in it."""
    start = os.path.dirname(os.path.abspath(path))
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=start, capture_output=True, text=True)
    root, found = top.stdout.strip() if top.returncode == 0 else start, set()
    for folder, folders, files in os.walk(root):
        folders[:] = [f for f in folders if f not in (".git", "node_modules", "__pycache__", ".venv", "venv")]
        for file in files:
            if file.endswith((".md", ".rst", ".log")):   # words about a flag don't change it
                continue
            full = os.path.join(folder, file)
            if os.path.islink(full) or os.path.samefile(full, path) or os.path.getsize(full) > 5_000_000:
                continue
            with open(full, "rb") as handle:
                text = handle.read()
            found |= {n for n in names if re.search(rb"\b" + n.encode() + rb"\b", text)}
    return found


def clean(path, text, only, checker, say):
    """(the new text, a record for each function)"""
    old = Module(text)
    flags = {n: v for n, v in old.constants.items() if type(v) is bool and n.isupper()}
    flags = {n: v for n, v in flags.items() if n not in mentioned_elsewhere(path, flags)} if flags else {}
    records, first, now = [], {}, text
    for name, node in old.functions.items():
        if only and name not in only:
            continue
        try:
            old.function(name)
            read(old, name)
        except Unsupported as error:
            records.append({"function": name, "verdict": "not covered", "why": str(error), "debt": []})
            say(records[-1])
            continue
        cleaner = rules.Cleaner(old, node, flags)
        did, body = cleaner.run(), cleaner.body
        key = rules.alike(node, body) + str(read(old, name).params and [t for _, t in read(old, name).params])
        loops = any(isinstance(n, (ast.For, ast.While)) for n in ast.walk(node))
        if key in first and loops and not node.args.defaults and not old.functions[first[key]].args.defaults:
            did = [*did, f"a copy of {first[key]}"]
            body = [ast.Return(ast.Call(rules.load(first[key]), [rules.load(a.arg) for a in node.args.args], []))]
        elif loops:
            first.setdefault(key, name)
        if not did:
            records.append({"function": name, "verdict": "clean", "why": "", "debt": []})
            say(records[-1])
            continue
        # Checked against the file as it is, and put into the file as changed so far.
        changed = rules.rewritten(text, node, body)
        if changed is None:
            records.append({"function": name, "verdict": "not covered", "why": "the layout of its first line", "debt": did})
            say(records[-1])
            continue
        record = {**checker.check(old, Module(changed), name), "debt": did}
        records.append(record)
        say(record)
        if record["verdict"] == "proved":
            now = rules.rewritten(now, Module(now).functions[name], body)
    # A flag that nothing mentions any more.
    for flag in flags:
        module = Module(now)
        at = next(s for s in module.tree.body if isinstance(s, ast.Assign) and rules.sets(s, flag))
        lines = now.splitlines(keepends=True)
        rest = "".join(lines[:at.lineno - 1] + lines[at.end_lineno:])
        if at.lineno == at.end_lineno and lines[at.lineno - 1].split("#")[0].count(";") == 0 and re.search(rf"\b{flag}\b", text.replace("".join(lines[at.lineno - 1:at.end_lineno]), "", 1)) \
                and not re.search(rf"\b{flag}\b", rest):
            now = rest
    return now, records


def main(argv=None):
    env = os.environ.get
    parser = argparse.ArgumentParser(prog="tq debt", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file")
    parser.add_argument("--against", metavar="NEW.py", help="check this version of the file, instead of a rewrite of tq's own")
    parser.add_argument("--function", action="append", help="only this function (may be repeated)")
    parser.add_argument("--write", action="store_true", help="change the file, for the functions that are proved")
    parser.add_argument("--json", metavar="FILE", help="write the record of each function here")
    parser.add_argument("--evidence", metavar="DIR", help="keep the TLA+ modules and the Rattle crates here")
    parser.add_argument("--tla", default=env("TQ_TLA_JAR"), metavar="JAR", help="tla2tools.jar ($TQ_TLA_JAR)")
    parser.add_argument("--rattle", default=env("TQ_RATTLE"), metavar="DIR", help="the folder rattle/ of Rattle's repository, built ($TQ_RATTLE)")
    parser.add_argument("--bazel", default=env("TQ_BAZEL", "bazelisk"), help="bazelisk ($TQ_BAZEL)")
    parser.add_argument("--workspace", default=env("TQ_RATTLE_WORKSPACE", os.path.expanduser("~/.cache/tq/rattle")), metavar="DIR",
                        help="where Bazel builds; keep it, as the first build takes about 25 minutes ($TQ_RATTLE_WORKSPACE)")
    parser.add_argument("--root", default=env("TQ_BAZEL_ROOT"), metavar="DIR", help="Bazel's output root ($TQ_BAZEL_ROOT)")
    args = parser.parse_args(argv)
    if args.against and args.write:
        parser.error("--write goes with tq's own rewrites; NEW.py is already written")
    missing = [what for what, ok in (("Java", shutil.which("java")), ("rustc", shutil.which("rustc")),
                                     ("tla2tools.jar (--tla)", args.tla and os.path.exists(args.tla))) if not ok]
    if missing:
        print("tq debt needs " + ", ".join(missing), file=sys.stderr)
        return 2

    def say(r):
        print(f"{r['verdict']:<12} {r['function']}" + (f": {r['why']}" if r["why"] else ""))
        for line in ([f"debt: {'; '.join(r['debt'])}"] if r.get("debt") else []) + ([f"TLC: {r['bounded']}"] if r.get("bounded") else []) \
                + [f"assumes: {a}" for a in r.get("assumes", [])]:
            print(f"{'':<13}{line}")
        sys.stdout.flush()

    try:
        with open(args.file, encoding="utf-8", newline="") as handle:
            text = handle.read()
        prover = rattle.Prover(args.rattle, args.bazel, args.workspace, args.root) if args.rattle else None
        checker = Checker(args.tla, prover, args.evidence)
        if args.against:
            with open(args.against, encoding="utf-8", newline="") as handle:
                old, new = Module(text), Module(handle.read())
            records = []
            for name in args.function or [n for n in old.functions if n in new.functions]:
                if not args.function and ast.dump(old.functions[name]) == ast.dump(new.functions[name]):
                    continue
                records.append(checker.check(old, new, name))
                say(records[-1])
            rest = lambda m: [ast.dump(s) for s in m.tree.body if not (isinstance(s, ast.FunctionDef) and s.name in old.functions and s.name in new.functions)]   # noqa: E731
            if not args.function and rest(old) != rest(new):
                records.append({"function": "(the rest of the file)", "verdict": "not covered", "why": "something outside the functions that both files have changed"})
                say(records[-1])
        else:
            now, records = clean(args.file, text, args.function, checker, say)
            if now != text:
                print("\n" + "".join(difflib.unified_diff(text.splitlines(True), now.splitlines(True), args.file, args.file)), end="")
                if args.write:
                    with open(args.file, encoding="utf-8", newline="") as handle:
                        if handle.read() != text:
                            raise RuntimeError(f"{args.file} changed in the meantime; nothing is written")
                    with open(args.file, "w", encoding="utf-8", newline="") as handle:
                        handle.write(now)
                    print(f"\nwritten to {args.file}")
    except (RuntimeError, OSError, SyntaxError, UnicodeDecodeError, ValueError, subprocess.SubprocessError) as error:
        print(f"tq debt: {error}", file=sys.stderr)
        return 2
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2)
            handle.write("\n")
    verdicts = {r["verdict"] for r in records}
    counts = ", ".join(f"{sum(r['verdict'] == v for r in records)} {v}" for v in ("proved", "different", "not proved", "not covered", "clean") if v in verdicts)
    print(f"\n{counts or 'no function changed'}")
    return 1 if "different" in verdicts else 3 if verdicts & {"not proved", "not covered"} else 0
