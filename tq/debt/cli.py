"""tq debt: clean up old Python functions, and change only what is proved to behave the same.

  tq debt FILE.py or FOLDER ..         find old habits, rewrite them, check and prove each rewrite, print the diff
  tq debt FILE.py --write              and change the file, for the functions that are proved
  tq debt OLD.py --against NEW.py      check and prove a rewrite that a person or an agent made

For each function: TLC, the TLA+ model checker, runs both versions on every small input and shows one on which they
differ.  CPython and rustc run the same inputs, so a mistake in the translation shows.  Then Rattle proves that the two
return the same for every input.  That covers small functions of plain values.  In any other function, only the control flow is
cleaned, and the proof is that both versions do the same things in the same order, whatever those are (see docs/DEBT.md).

Exit status: 0 every change is proved, 1 an input on which a change differs, 2 the tool could not run, 3 some change is
not proved or not covered."""
import argparse
import ast
import collections
import concurrent.futures
import configparser
import contextlib
import difflib
import functools
import hashlib
import io
import json
import mmap
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
import tomllib

from . import flow, modern, rattle, rules, tidy, tla, together, tried
from .model import Module, Mistranslated, Unsupported, constants_read, contradicted, read, signature, source_lines, without_docstring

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
        self.jar, self.prover, self.evidence, self.known = jar, prover, evidence, {}

    def check(self, old, new, name):
        """{"verdict": "proved" | "different" | "not proved" | "not covered", "why", ..} for one function in two modules"""
        try:
            record = self.checked(old, new, name)
            if record["verdict"] == "proved" and any(x.endswith("(it has no annotation)") for x in record["assumes"]):
                found = tried.tried(old, new, name)   # what a wrong guess would mean
                if found and "input" in found:
                    record["assumes"].insert(0, f"no call is like this one, where they do differ: {found['why']}")
            return record
        except Mistranslated as error:   # the other functions can still be judged
            return {"function": name, "assumes": [], "verdict": "not covered", "why": f"a mistake in tq debt itself, please report it: {error}"}

    def checked(self, old, new, name):
        out = {"function": name, "assumes": []}
        try:
            if signature(old.function(name)) != signature(new.function(name)):
                raise Unsupported("the signature changed")
            mine, theirs = constants_read(old, name), constants_read(new, name)
            free = tuple(sorted(c for c in mine & theirs if type(old.constants[c]) is type(new.constants[c]) is not str and old.constants[c] == new.constants[c]))
            codes = {}
            before, after = read(old, name, free, codes), read(new, name, free, codes)
            if before.params != after.params:
                raise Unsupported("the two versions use the parameters as different types; annotate them")
            if before.strings != after.strings:
                raise Unsupported("the two versions use strings in different places; annotate the parameters")
            if before.result != after.result:
                raise Unsupported(f"one version returns {before.result}, the other {after.result}")
            out["assumes"] = (before if before.only_equal == after.only_equal else after if before.only_equal else before).assumed + [f"nothing changes {c} from {m.constants[c]!r} while the program runs"
                                               for m, used in ((old, mine), (new, theirs)) for c in sorted(used - set(free))]
            out["assumes"] += [f"nothing makes {c} anything but {'a bool' if type(old.constants[c]) is bool else 'an int'}" for c in free]
            if called(old, name) != called(new, name):
                out["assumes"] += [f"nothing replaces {n} while the program runs" for n in (called(old, name), called(new, name)) if n]
            out["assumes"] = list(dict.fromkeys(out["assumes"]))
            guessed = [c.split()[0] for c in out["assumes"] if c.endswith(" is a bool (it has no annotation)")]
            leans = guessed and rules.rests_on_a_guess(old.functions[name], new.functions[name], guessed, (old, new))
            if leans:
                raise Unsupported(f"it is right only if {leans} is a bool, and that is a guess: write {leans}: bool if it is one")
            lists = [c.split()[0] for c in out["assumes"] if " is a list " in c and c.endswith("(it has no annotation)")]
            out["assumes"] += rules.dangers(old.functions[name], new.functions[name], lists, (old, new))
            broken = contradicted(old, name, out["assumes"]) or contradicted(new, name, out["assumes"])
            if broken:
                raise Unsupported(broken)
            found = tla.check(self.jar, before, after, [old.constants[c] for c in free])
        except Unsupported as error:
            return {**out, "verdict": "not covered", "why": str(error)}
        self.keep(name, {("Debt.tla",): found["module"], ("Debt.cfg",): found["config"]})
        difference = run_python(old, new, name, before, free, found["results"], codes)
        if difference:
            raise Mistranslated(f"the translation to TLA+ is wrong: {difference}")
        if not found["holds"]:
            call = f"{name}({', '.join(repr(v) for v in spelled(before, found['input'], codes)[:len(before.params) - len(free)])})"
            for side in ("old", "new") if "" in before.strings else ():
                if found[side][0] == "value":
                    found[side] = ("value", spell(found[side][1], codes))
            given = "".join(f", with {c} = {v}" for c, v in zip(free, found["input"][len(before.params) - len(free):]))
            result = {**out, "input": call + given, "old": tla.shown(found["old"]), "new": tla.shown(found["new"])}
            if found["old"][0] == "forever":
                return {**result, "verdict": "not covered", "why": f"the old version is {result['old']} on {call}"}
            return {**result, "verdict": "different", "why": "{}{}: before {}, after {}".format(call, given, *flow.apart(result["old"], result["new"], 200))}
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
            raise Mistranslated(f"the translation to Rattle is wrong: {difference}")
        if self.prover is None:
            return {**out, "verdict": "not proved", "why": "no Rattle given (--rattle or $TQ_RATTLE)"}
        proved, why = self.prover.prove(files, crate)
        out["assumes"].append("ints fit in 64 bits")
        return {**out, "verdict": "proved" if proved else "not proved", "why": why}

    def check_flow(self, old, new, name, rebound):
        """The same record, for two versions (as ast nodes) of any function, by the order of what they do.  A difference in
        that order need not matter, so this never says "different"."""
        out = {"function": name, "assumes": []}
        try:
            pieces = flow.pieces(flow.own(old), flow.own(new), rebound)
            for piece in pieces:
                proved, why = self.piece(piece, name)
                if not proved:
                    return {**out, "verdict": "not proved", "why": why}
        except Unsupported as error:
            return {**out, "verdict": "not covered", "why": str(error)}
        if not pieces:
            return {**out, "verdict": "proved", "why": "", "bounded": "not needed: the same code"}
        ways = " + ".join(str(2 ** len(p.answers)) for p in pieces)
        return {**out, "verdict": "proved", "why": "", "bounded": f"the same events in the same order, for every way its tests can turn out ({ways})"}

    def model_checked(self, form):
        """What TLC finds for one form of piece, once rustc's build of it agrees."""
        name, before, after, files, plain = form
        found = tla.check(self.jar, before, after)
        self.keep(name, {("Debt.tla",): found["module"], ("Debt.cfg",): found["config"]})
        if found["holds"]:
            self.keep(name, files)
            difference = rattle.run_rust(plain, before, found["results"])
            if difference:
                raise RuntimeError(f"{name}: the translation to Rattle is wrong: {difference}")
        return found

    def prepare(self, pieces, at_once=24):
        """Decide each form that is new among [(piece, name)], several at a time, for piece() to find.  Where Python gives other
        events already nothing is left to prove, so TLC is only asked if there is a folder to keep its files in."""
        forms = {}
        for piece, name in pieces:
            if not self.evidence and piece.traces(0) != piece.traces(1):
                continue
            before, after = piece.functions
            files, plain = rattle.crate(before, after, "tq_debt_flow")
            key = tuple(sorted(files.items()))
            if key not in self.known:
                forms.setdefault(key, (name, before, after, files, plain))
        holds = []
        with concurrent.futures.ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 1) - 1))) as pool:
            for (key, form), found in zip(forms.items(), pool.map(self.model_checked, forms.values())):
                if found["holds"]:
                    holds.append((key, form, [{tuple(r[0]): r[side][1] for r in found["results"]} for side in (1, 2)]))
                else:
                    self.known[key] = found["input"], found["old"][1], found["new"][1]
        verdicts = self.proved([form for _, form, _ in holds], at_once)
        for (key, _, model), (proved, why) in zip(holds, verdicts):
            self.known[key] = proved, why, model

    def proved(self, forms, at_once):
        """[(whether it is proved, why not)].  First many forms in a crate, and a few crates in a build.  The forms of a crate
        that Rattle refuses get one each, to see which it was."""
        if not self.prover:
            return [(False, "no Rattle given (--rattle or $TQ_RATTLE)")] * len(forms)
        if len(forms) < 2:
            return [self.prover.prove(form[3], "tq_debt_flow") for form in forms]
        groups, out = [forms[i:i + at_once] for i in range(0, len(forms), at_once)], []
        for i in range(0, len(groups), 4):
            some = groups[i:i + 4]
            names = [f"tq_debt_flows_{n}" for n in range(len(some))]
            crates = [(rattle.together([form[1:3] for form in group], name), name) for group, name in zip(some, names)]
            for group, (proved, _) in zip(some, self.prover.prove_all(crates)):
                if proved:
                    out += [(True, "")] * len(group)
                else:
                    names = [f"tq_debt_flow_{n}" for n in range(len(group))]
                    out += self.prover.prove_all([(rattle.crate(form[1], form[2], name)[0], name) for form, name in zip(group, names)])
        return out

    def piece(self, piece, name):
        """(whether it is proved, why not).  Pieces of one form are proved once."""
        self.prepare([(piece, name)])
        mine = [piece.traces(0), piece.traces(1)]
        if self.evidence or mine[0] == mine[1]:
            a, b, c = self.known[tuple(sorted(rattle.crate(*piece.functions, "tq_debt_flow")[0].items()))]
        else:
            alike = lambda k: next((i for i, (x, y) in enumerate(zip(mine[0][k], mine[1][k])) if x != y), len(mine[0][k]))   # noqa: E731
            a = max((k for k, v in mine[0].items() if v != mine[1][k]), key=alike)   # where they part last says most
            b, c = mine[0][a], mine[1][a]
        if isinstance(a, bool):
            if c != mine:
                raise RuntimeError(f"{name}: the translation to TLA+ is wrong: CPython gives other events")
            if not a and b.startswith("open goals"):
                b = f"Rattle did not finish the proof, though TLC finds no difference ({b}). This happens from about 9 tests in one piece"
            return a, b
        if mine[0][tuple(a)] != b or mine[1][tuple(a)] != c:
            raise RuntimeError(f"{name}: the translation to TLA+ is wrong: CPython gives other events")
        same = next((i for i, (x, y) in enumerate(zip(b, c)) if x != y), min(len(b), len(c)))
        first = f" after {same} steps that are the same" if same > 1 else ""
        same = same if same > 1 else 0
        before, after = piece.spelled(b[same:], c[same:])
        return False, f"it does other things, or in another order{first}. Before: {before}. After: {after}"

    def keep(self, name, files):
        for parts, text in files.items() if self.evidence else ():
            path = os.path.join(self.evidence, name, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)


def by_name(module):
    """Whether the file reads or changes names of its own in ways that don't show which, such as setattr(module, name, ..)."""
    if any(isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and any(isinstance(n, ast.Name) and n.id == "__name__" for n in ast.walk(s)) for s in module.tree.body):
        return True   # load_into(__name__) may set anything here
    return any((isinstance(n, ast.Name) and n.id in ("globals", "locals", "vars", "setattr", "delattr", "exec", "eval", "__dict__"))
               or (isinstance(n, ast.Attribute) and n.attr in ("__dict__", "modules", "import_module", "__code__")) for n in ast.walk(module.tree))


def called(module, name):
    """The function of the file whose result this one returns, if that is all that it does."""
    body = without_docstring(module.functions[name].body)
    call = body[0].value if len(body) == 1 and isinstance(body[0], ast.Return) else None
    return call.func.id if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in module.functions else None


# "orders.has_sku", "has_sku", patch.multiple(orders, has_sku=..), and orders.has_sku unless it is called there: it may be set, as in `with x as orders.has_sku`
PATCHED = rb"""['"](?:[\w.]+\.)?%s['"]|\bmultiple\([^)]*\b%s\s*=|\.%s\b(?!\s*\()"""


NAMED = []     # the folders that the tool was asked to go through
SIGNS = (".git", ".hg", ".svn")
SETTINGS = ("pyproject.toml", "setup.py", "setup.cfg", "tox.ini", "manage.py", "requirements.txt", "Pipfile", "__init__.py")


def project(folder):
    """The folder of the whole project that a folder is in: the repository, or without one the highest folder that has its settings,
    is a package, holds one, or was named.  Git isn't asked, as it says nothing of a repository that belongs to someone else."""
    folder = os.path.realpath(folder)
    above = [folder]
    while os.path.dirname(above[-1]) != above[-1]:
        above.append(os.path.dirname(above[-1]))
    signs = [each for each in above if any(os.path.exists(os.path.join(each, sign)) for sign in SIGNS)]
    for each in signs:
        if each is signs[-1] or not os.path.isfile(os.path.join(each, ".git")):   # a file is a repository in another, as a submodule is
            return each
    named, best, home = {os.path.realpath(n) for n in NAMED}, folder, os.path.realpath(os.path.expanduser("~"))
    for i, each in enumerate(above[:-1]):
        package = i and os.path.exists(os.path.join(above[i - 1], "__init__.py"))
        if each in named or each != home and (package or any(os.path.exists(os.path.join(each, name)) for name in SETTINGS)):
            best = each
    return best


def who_reads(root, what):
    """The Python files of a project that read docstrings or type hints."""
    out = []
    for path in python_files([root]):
        try:
            if re.search(READERS[what], source(path)[0]):
                out.append(os.path.relpath(path, root))
        except (SyntaxError, UnicodeDecodeError, ValueError, OSError):
            pass
    return out


MOST_FILES = 300_000     # in a project, with what links in it lead to
KNOWN = {}     # what was found so far in this run, as it is asked for the same file again and again
ELSEWHERE = [0]     # how often it was asked what is in other files


def mentioned_elsewhere(path, names, form=rb"\b%s\b"):
    """The names that another file of the project has in it, in this form."""
    ELSEWHERE[0] += 1
    new = {n for n in names if (path, n, form) not in KNOWN}
    if new:
        found = search(path, new, form)
        KNOWN.update({(path, n, form): n in found for n in new})
    return {n for n in names if KNOWN[path, n, form]}


def search(path, names, form):
    """Those of the names that another file of the project has in it."""
    folder = os.path.dirname(os.path.abspath(path))
    mine, found, seen, todo, count = os.path.realpath(path), set(), set(), [project(folder)], 0
    while todo and len(found) < len(names):
        here = os.path.realpath(todo.pop())
        if here in seen:
            continue   # by a link, or a second one
        seen.add(here)
        try:
            entries = list(os.scandir(here))
            for entry in entries:
                if entry.is_dir():
                    if entry.name not in (".git", "node_modules", "__pycache__") and not os.path.exists(os.path.join(entry.path, "pyvenv.cfg")):
                        todo.append(entry.path)
                elif entry.is_file() and os.path.realpath(entry.path) != mine:   # no pipe, which would never end, and no link to nowhere
                    found |= in_file(entry.path, set(names) - found, form)
                    count += 1
        except OSError:
            return set(names)   # it can't be known, so it may be
        if count > MOST_FILES:
            return set(names)
    return found


def in_file(path, names, form):
    """Those of the names that a file has in it, in this form."""
    forms = {n: form.replace(b"%s", n.encode()) for n in names}
    with open(path, "rb") as handle:
        if os.fstat(handle.fileno()).st_size > 5_000_000:
            with mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as text:
                return {n for n in names if text.find(n.encode()) >= 0 and re.search(forms[n], text) or text.find(n.encode("utf-16-le")) >= 0}
        text = handle.read()
    if b"\0" in text[:1000]:
        text = text.replace(b"\0", b"")   # UTF-16, as PowerShell writes it
    if path.endswith((".md", ".rst", ".log")):   # words about a flag don't change it, but doctest runs these lines
        text = b"\n".join(re.findall(rb"(?m)^\s*(?:>>>|\.\.\.) .*$", text))
    return {n for n in names if n.encode() in text and re.search(forms[n], text)}


def tidied(text, only, done, checker, say, width, skip=()):
    """(the new text, a record for each function whose control flow could be tidied): the functions that clean() can't read."""
    module = Module(text)
    rebound, names = frozenset(module.bound) | (flow.ALWAYS_BOOL if "*" in module.top else frozenset()), tidy.functions(module.tree)
    for parts in (tidy.parts(text), [(text, (), {n: n for n in names})]):
        records, out, edited = [], [], []
        for part, beyond, local in parts:
            for name in local:
                if name not in done and (not only or name in only):
                    part, record = one_tidied(part, name, local, beyond, rebound, checker, width, skip)
                    if record:
                        records.append(record)
                        edited += [name] * (record["verdict"] == "proved")
            out.append(part)
        now = "".join(out)
        if now == text or (list(tidy.functions(ast.parse(now))) == list(names) and ast.dump(outside(text, edited)) == ast.dump(outside(now, edited))):
            break   # else the parts of the file hang together in a way that nobody foresaw, so once more in one piece
    for record in records:
        say(record)
    return now, records


def one_tidied(text, name, local, beyond, rebound, checker, width, skip):
    """(the part of a file with one function tidied, if that is proved, and the record, if there was anything to do)"""
    changed, did = tidy.tidy(text, local[name], rebound, width, skip, beyond)
    if not did:
        return text, None
    trees = ast.parse(text), ast.parse(changed)
    old, new = map(tidy.functions, trees)
    if list(old) != list(new) or not same_outside(trees, (text, changed), (old[local[name]], new[local[name]])):
        record = {"function": name, "verdict": "not covered", "why": "the edit reached beyond the function"}
    else:
        record = checker.check_flow(old[local[name]], new[local[name]], name, rebound)
    record = {**record, "debt": [f"{w} ({did.count(w)})" if did.count(w) > 1 else w for w in dict.fromkeys(did)]}
    return changed if record["verdict"] == "proved" else text, record


def foreseen(text, only, width, skip=()):
    """[(piece, function)] that tidied() will probably ask about."""
    module, out = Module(text), []
    rebound = frozenset(module.bound) | (flow.ALWAYS_BOOL if "*" in module.top else frozenset())
    for part, beyond, names in tidy.parts(text):
        nodes = tidy.functions(ast.parse(part)) if names else {}
        for name, local in names.items():
            changed, did = tidy.tidy(part, local, rebound, width, skip, beyond) if not only or name in only else (part, [])
            if did:
                new = tidy.functions(ast.parse(changed)).get(local)
                try:
                    out += [(p, name) for p in flow.pieces(flow.own(nodes[local]), flow.own(new), rebound)] if new else []
                except Unsupported:
                    pass
    return out


def too_long(text, only, width, skip=()):
    """The functions with an edit that is left out only because its line would be longer than `width`."""
    module = Module(text)
    rebound = frozenset(module.bound) | (flow.ALWAYS_BOOL if "*" in module.top else frozenset())
    source, out = tidy.Source(text), []
    for name, node in tidy.functions(module.tree).items():
        if not only or name in only:
            short, any_length = ([e[:3] for e in tidy.edits(source, node, rebound, w) if not tidy.skipped(e[0], skip)] for w in (width, 10 ** 6))
            if len(any_length) > len(short):
                out.append(name)
    return out


def unix(text):
    """(the text with "\\n" for line ends, what they were).  Python reads "\\r\\n" as "\\n", in strings too.  A mixture stays as it is."""
    if "\r\n" in text and "\r" not in text.replace("\r\n", "") and "\n" not in text.replace("\r\n", ""):
        return text.replace("\r\n", "\n"), "\r\n"
    return text, "\n"


def outside(text, names):
    """The file without the bodies of some functions."""
    tree = ast.parse(text)
    for name, node in tidy.functions(tree).items():
        if name in names:
            for other in ast.walk(node):   # its hints too, as they go with it; what a call of it runs is in its body
                if isinstance(other, ast.arg):
                    other.annotation = None
            node.body, node.returns = [], None
    return tree


def same_outside(trees, texts, functions):
    """Are two files the same outside a function that both have?  A statement that is spelled the same is the same: only the others are compared."""
    lines = [t.split("\n") for t in texts]   # as Python counts them; splitlines() also stops at other characters

    def spelled(side, s):
        top = min([s.lineno, *(d.lineno for d in getattr(s, "decorator_list", []))])
        return s.col_offset, s.end_col_offset, lines[side][top - 1:s.end_lineno]

    def same(one, two):
        if len(one) != len(two):
            return False
        for x, y in zip(one, two):
            if type(x) is not type(y):
                return False
            if spelled(0, x) == spelled(1, y):
                continue
            if isinstance(x, ast.ClassDef):
                bodies = x.body, y.body
                x.body, y.body = [], []
                head = ast.dump(x) == ast.dump(y)
                x.body, y.body = bodies
                if not head or not same(*bodies):
                    return False
            elif ast.dump(x) != ast.dump(y):
                return False
        return True

    kept = [(f.body, f.returns, [(a, a.annotation) for a in ast.walk(f) if isinstance(a, ast.arg)]) for f in functions]
    for f, (_, _, hints) in zip(functions, kept):
        f.body, f.returns = [], None
        for a, _ in hints:
            a.annotation = None
    try:
        return same(trees[0].body, trees[1].body)
    finally:
        for f, (body, returns, hints) in zip(functions, kept):
            f.body, f.returns = body, returns
            for a, hint in hints:
                a.annotation = hint


def python_files(paths, links=False):
    """Those named, and those in the folders named: without links, only links (True), or both (None).  Writing through a link would
    change a file that has another name too, or that is not in the folder at all."""
    for path in paths:
        if os.path.isdir(path):
            for folder, folders, files in os.walk(path):
                folders[:] = sorted(f for f in folders if f not in (".git", "node_modules", "__pycache__", ".venv", "venv"))
                found = [os.path.join(folder, f) for f in sorted(files) if f.endswith(".py")]
                yield from (f for f in found if links in (None, os.path.islink(f)))
        else:
            yield path


def line_length(path):
    """The longest line for a file: that of black or ruff where the project sets them up, or that of flake8 if it is less than 100, or 100."""
    return length_in(os.path.dirname(os.path.abspath(path)))


@functools.lru_cache(maxsize=None)
def length_in(folder):
    asked, limits = [], []
    for name in ("pyproject.toml", "ruff.toml", ".ruff.toml", "setup.cfg", "tox.ini", ".flake8"):
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                text = handle.read()
            if name.endswith(".toml"):
                found = tomllib.loads(text)
                tools = found.get("tool", {}) if name == "pyproject.toml" else {"ruff": found}
                for tool in ("black", "ruff"):
                    if tool in tools:
                        length = tools[tool].get("line-length", 88 if tool == "black" or "format" in tools[tool] else None)
                        asked += [length] if type(length) is int else []
            else:
                found = configparser.RawConfigParser()
                found.read_string(text)
                limits += [int(found[part]["max-line-length"]) for part in ("flake8", "pycodestyle") if part in found and "max-line-length" in found[part]]
        except (OSError, ValueError, AttributeError, TypeError, configparser.Error):   # not there, or not as it should be
            continue
    if asked or limits:
        return max(40, min(asked) if asked else min(100, *limits))
    above = os.path.dirname(folder)
    return 100 if above == folder or os.path.exists(os.path.join(folder, ".git")) else length_in(above)


def clean(path, text, only, checker, say, width=100, skip=()):
    """(the new text, a record for each function)"""
    old = Module(text)
    dynamic = by_name(old)
    flags = {n: v for n, v in old.constants.items() if type(v) is bool and n.isupper() and not dynamic}
    texts = " ".join(n.value for n in ast.walk(old.tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)) if flags else ""
    flags = {n: v for n, v in flags.items() if not re.search(rf"\b{n}\b", texts)}   # __all__ = ["NEW"], or getattr(m, "NEW")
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
        if key in first and loops and not node.args.defaults and not old.functions[first[key]].args.defaults \
                and not dynamic and not mentioned_elsewhere(path, [first[key]], PATCHED):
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
            records.append({"function": name, "verdict": "not covered", "why": "the layout of its first line, or a comment in it for a tool, such as # noqa, which has to stay at its line", "debt": did})
            say(records[-1])
            continue
        record = {**checker.check(old, Module(changed), name), "debt": did}
        records.append(record)
        say(record)
        if record["verdict"] == "proved":
            now = rules.rewritten(now, Module(now).functions[name], body)
    now, more = tidied(now, only, {r["function"] for r in records if r["verdict"] in ("different", "not proved")}, checker, say, width, skip)
    values = {r["function"]: r for r in records if r["verdict"] == "proved"}
    for r in more:   # the same as before by its values, and that the same by its control flow
        first = values.get(r["function"])
        if first and r["verdict"] == "proved":
            r.update(debt=first["debt"] + r["debt"], bounded="; then ".join(x["bounded"] for x in (first, r) if x.get("bounded")), assumes=list(dict.fromkeys([*first.get("assumes", ()), *r.get("assumes", ())])))
    more = [r for r in more if r["verdict"] == "proved" or r["function"] not in values]
    done = {r["function"] for r in more}
    records = [r for r in records if r["function"] not in done] + more
    # A flag that nothing mentions any more.  Only a private one: a framework may read the others by name, as Django does its settings.
    for flag in flags:
        if not flag.startswith("_"):
            continue
        module = Module(now)
        at = next(s for s in module.tree.body if isinstance(s, ast.Assign) and rules.sets(s, flag))
        lines = source_lines(now)
        rest = "".join(lines[:at.lineno - 1] + lines[at.end_lineno:])
        if at.lineno == at.end_lineno and lines[at.lineno - 1].split("#")[0].count(";") == 0 and re.search(rf"\b{flag}\b", text.replace("".join(lines[at.lineno - 1:at.end_lineno]), "", 1)) \
                and not re.search(rf"\b{flag}\b", rest):
            now = rest
    return now, records


def left_over(text, now):
    """The flags that a file no longer uses itself, but still has."""
    return [n for n, v in Module(now).constants.items() if type(v) is bool and n.isupper()
            and len(re.findall(rf"\b{n}\b", now)) == 1 < len(re.findall(rf"\b{n}\b", text))]


def changed(old, new, only=()):
    """(name, what the comparison assumes, the two versions to compare) for each function that both modules have and that changed:
    without a docstring or type hints that changed, and what both spell differently in one spelling."""
    taken = {n for m in (old, new) for n in [*m.bound, *m.top, *(x.arg for x in ast.walk(m.tree) if isinstance(x, ast.arg))]}
    a, b = tidy.functions(old.tree), tidy.functions(new.tree)
    for name in only or [n for n in a if n in b]:
        if name in a and name in b and (only or ast.dump(flow.own(a[name])) != ast.dump(flow.own(b[name]))):
            aside = [what for what, x, y in zip(("docstring", "type hints"), flow.notes(a[name]), flow.notes(b[name])) if x != y]
            versions = [flow.own(flow.without_notes(f) if aside else f) for f in (a[name], b[name])]
            if aside and ast.dump(versions[0]) == ast.dump(versions[1]):   # nothing else changed, as after a tool that adds hints
                yield name, [f"nothing reads its {' or '.join(aside)}, which changed"], versions
                continue
            written = versions
            versions, assumed = modern.alike(*versions, taken, [own_method(m, f) for m, f in ((old, a[name]), (new, b[name]))])
            if assumed and same_ways(*written, rebound_in(old, new)):
                versions, assumed = written, []   # as when only a line that never runs is spelled differently
            yield name, [f"nothing reads its {' or '.join(aside)}, which changed"] * bool(aside) + assumed, versions


def own_method(module, function):
    """(class, first parameter) for a method, unless the class's name stands for something else too: super() goes by the class."""
    found = modern.method_of(module.tree, function)
    return found if found and module.bound.count(found[0]) == 1 else None


def same_ways(old, new, rebound):
    """Whether two versions do the same, as they are written, by Python's own run of the pieces.  What it is good for still has to be proved."""
    try:
        return all(piece.traces(0) == piece.traces(1) for piece in flow.pieces(old, new, rebound))
    except Unsupported:
        return False


def rebound_in(old, new):
    return set(old.bound) | set(new.bound) | (flow.ALWAYS_BOOL if "*" in old.top | new.top else set())


def source(path):
    """(the text of a Python file, its encoding), with the encoding that its first lines or its byte-order mark give"""
    with open(path, "rb") as handle:
        raw = handle.read()
    encoding = tokenize.detect_encoding(io.BytesIO(raw).readline)[0]
    text = raw.decode(encoding)
    if text.encode(encoding) != raw:
        raise ValueError(f"it would not be the same again after reading it as {encoding}")
    return text, encoding


def replace(path, data):
    """Give a file new bytes, all at once: whatever happens in between, it has the old ones or the new ones.  A file with more
    names (hard links), or whose folder or owner doesn't allow that, is written in place, never emptied first."""
    path = os.path.realpath(path)
    was, folder = os.stat(path), os.path.dirname(path)
    if not os.access(path, os.W_OK):
        raise PermissionError(f"{path} can't be written")
    temp = None
    try:
        if was.st_nlink == 1 and os.access(folder, os.W_OK):
            number, temp = tempfile.mkstemp(".tmp", ".tq-", folder)
            with os.fdopen(number, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            shutil.copystat(path, temp)
            os.utime(temp)
            now = os.stat(temp)
            if hasattr(os, "chown") and (now.st_uid, now.st_gid) != (was.st_uid, was.st_gid):
                try:
                    os.chown(temp, was.st_uid, was.st_gid)
                    os.chmod(temp, was.st_mode & 0o7777)
                except PermissionError:
                    os.unlink(temp)
                    temp = None
            if temp:
                os.replace(temp, path)
                temp = None
                return
        with open(path, "r+b") as handle:
            handle.write(data)
            handle.truncate()
    finally:
        if temp:
            os.unlink(temp)


def both_read(old_path, new_path):
    texts = [source(path)[0] for path in (old_path, new_path)]
    return texts, [Module(t) for t in texts]


def foreseen_against(old_path, new_path, only):
    """[(piece, function)] that against() will ask about."""
    out, (old, new) = [], both_read(old_path, new_path)[1]
    for name, _, versions in changed(old, new, only):
        try:
            for piece in flow.pieces(*map(flow.own, versions), rebound_in(old, new)):
                out.append((piece, name))
                if piece.traces(0) != piece.traces(1):
                    break   # the ones after it are not asked about
        except Unsupported:
            pass
    return out


def changes(old, new, most=3):
    """Where to look, for a reason that doesn't say it: the first lines that differ, as Python would write them."""
    one, two = ([line.strip() for line in ast.unparse(f).splitlines()] for f in (old, new))
    one, two = ([line for line in lines if line not in ("else:", "pass", "return", "return None")] for lines in (one, two))
    out = []
    for kind, a, b, c, d in difflib.SequenceMatcher(None, one, two, False).get_opcodes():
        for i in range(max(b - a, d - c) if kind != "equal" else 0):
            out.append(" became ".join(flow.apart(*(t[at] if at < end else "nothing" for t, at, end in ((one, a + i, b), (two, c + i, d))), 100)))
    more = f"; and {len(out) - most} more" if len(out) > most else ""
    return f". Changed: {'; '.join(out[:most])}{more}" if out else ""


def rest_of_file(texts, both):
    """A record for what is outside the functions that both files have, or None if that is the same."""
    trees = [outside(t, both) for t in texts]
    for n in (n for t in trees for n in ast.walk(t) if isinstance(n, ast.Constant)):
        n.kind = None   # u"x" is "x"
    if ast.dump(trees[0]) == ast.dump(trees[1]):
        return None
    record = {"function": "(the rest of the file)", "assumes": []}
    why = "something outside the functions that both files have changed" + changes(*trees)
    notes = [{}, {}]
    for tree, found in zip(trees, notes):
        homes = [("the file", tree)]
        for name, home in homes:   # it grows
            homes += [(f"class {c.name}", c) for c in home.body if isinstance(c, ast.ClassDef)]
            if ast.get_docstring(home, False) is not None:
                found.setdefault(name, []).append(ast.dump(home.body.pop(0)))
    if ast.dump(trees[0]) != ast.dump(trees[1]):
        return {**record, "verdict": "not covered", "why": why}
    said = " and ".join(n for n in dict.fromkeys([*notes[0], *notes[1]]) if notes[0].get(n) != notes[1].get(n))
    if any("__doc__" in t for t in texts):
        return {**record, "verdict": "not covered", "why": f"the docstring of {said} changed, and something in the file reads a docstring"}
    return {**record, "verdict": "proved", "why": "", "bounded": "not needed: the same code", "assumes": [f"nothing reads the docstring of {said}, which changed"]}


# What reads those of a function.  A bare `__doc__` is that of the file.
READERS = {"docstring": r"\.__doc__\b|['\"]__doc__|\bgetdoc\b", "type hints": r"\b__annotate__\b|\b__annotations__\b|\bannotationlib\b|\bget_type_hints\b|\bget_annotations\b|\bgetfullargspec\b|\bsignature\("}


def against(old_path, new_path, only, checker, say):
    """A record for each function that differs between two files, and one if anything else does."""
    texts, (old, new) = both_read(old_path, new_path)
    a, b = tidy.functions(old.tree), tidy.functions(new.tree)
    records = []
    for name in only or ():
        if name not in a or name not in b:
            raise RuntimeError(f"no function {name} in both files")
    for name, assumed, versions in changed(old, new, only):
        record = checker.check(old, new, name) if name in old.functions and name in new.functions else {"verdict": "not covered", "why": ""}
        if record["verdict"] in ("not covered", "not proved"):
            second = checker.check_flow(*versions, name, rebound_in(old, new))
            if second["verdict"] == "proved":
                second["assumes"] += assumed
                doubted = [a[:-len(modern.DOUBTED)] for a in assumed if a.endswith(modern.DOUBTED)]
                if doubted:
                    second.update(verdict="not proved", why=f"the same if these are plain texts: {', '.join(doubted)}.  With others, such as Markup, + does something of its own")
            if second["verdict"] == "not covered":
                second["why"] += changes(*versions)
            if second["verdict"] != "proved" and "in the file it is also" in record["why"]:
                second["why"] += f". By its values: {record['why']}"
            if second["verdict"] == "proved" or record["verdict"] == "not covered":
                record = second
        elif record["verdict"] == "proved":   # by its values, which say nothing of a docstring or hint that changed
            record["assumes"] = [x for x in assumed if x.startswith("nothing reads its ")] + record.get("assumes", [])
        aside = [x for x in record.get("assumes", ()) if x.startswith("nothing reads its ")]
        read = [what for what, form in READERS.items() if any(what in x for x in aside) and any(re.search(form, t) for t in texts)]
        if record["verdict"] == "proved" and read:
            record.update(verdict="not proved", why=f"its {' and its '.join(read)} changed, and something in the file reads such")
        broken = record["verdict"] == "proved" and (contradicted(old, name, record.get("assumes", ())) or contradicted(new, name, record.get("assumes", ())))
        if broken:
            record.update(verdict="not proved", why=broken)
        if record["verdict"] in ("not proved", "not covered"):
            found = tried.tried(old, new, name)
            if found and "input" in found and found["guessed"]:   # perhaps it never gets that, so it is no verdict
                record["why"] += f". They differ on {found['differ']:,} of {found['of']:,} inputs, such as {found['why']}. The types of its values are a guess, so see whether it is ever called so"
            elif found and "input" in found:
                record = {**record, "verdict": "different", **found}
            elif found and found["same"]:
                record["why"] += f". They return the same on {found['same']:,} small inputs that were tried{', of guessed types' if found['guessed'] else ''}, which proves nothing"
        records.append(record)
        say(record)
    if not only:
        record = rest_of_file(texts, [n for n in a if n in b])
        if record:
            records.append(record)
            say(record)
    return records


def lined_up(a, b):
    """The folders in two folders that hold the same files, as for x-1.0/x and x-2.0/x, or None: what most files point at."""
    named, votes = collections.defaultdict(list), collections.Counter()
    for path in b:
        named[os.path.basename(path)].append(path.split(os.sep))
    for path in a:
        one = path.split(os.sep)
        for two in named[os.path.basename(path)]:
            same = next((i for i, (x, y) in enumerate(zip(reversed(one), reversed(two))) if x != y), min(len(one), len(two)))
            votes[os.sep.join(one[:-same]), os.sep.join(two[:-same])] += same
    return max(votes, key=votes.get) if votes else None


# What Python 3 says of print "x", exec "x", 0777, def f((a, b)) and, in some versions, a <> b.  Of others, such as `except E, e:`, it says nothing so clear.
PYTHON_2 = re.compile(r"Missing parentheses in call to '(print|exec)'|instead of '<>'|leading zeros in decimal|parameters cannot be parenthesized", re.I)


def unread(path, why, verdict="not read"):
    """The record of a file that nothing is known of, so that who reads only the report or the last line knows."""
    if isinstance(why, SyntaxError) or isinstance(why, str) and "(<unknown>, line " in why:
        if PYTHON_2.search(str(why)):
            why = f"{why}.  It looks like Python 2, which tq debt can't read: bring it to Python 3 first"
        else:
            why = f"{why}.  This is Python {sys.version_info[0]}.{sys.version_info[1]}: if the file is for a newer one, run tq with that; if it is for Python 2, bring it to Python 3 first"
    print(f"{path}: {verdict}: {why}", file=sys.stderr)
    return {"file": path, "function": "(the file)", "verdict": verdict, "why": str(why)}


def folders_against(old, new, only, checker, say):
    """(a record for each function that differs between two folders, how many files could not be read)"""
    a, b = ({os.path.relpath(p, top): p for p in python_files([top], None)} for top in (old, new))
    if not a or not b:
        raise RuntimeError(f"no Python files in {old if not a else new}")
    if not set(a) & set(b):
        found = lined_up(a, b)
        raise RuntimeError(f"no Python file has the same path in {old} and in {new}" + (
            f". Did you mean {os.path.join(old, found[0])} and {os.path.join(new, found[1])}?" if found else ""))
    records = [{"file": path, "function": "(the file)", "verdict": "not covered", "why": f"only in the {'old' if path in a else 'new'} folder"}
               for path in sorted(set(a) ^ set(b)) if not only]
    ahead, ready, failed, both = [], [], 0, sorted(set(a) & set(b))

    def look(path):
        """(the functions to look at, what against() will ask about), None if there are none, or why the file can't be read"""
        try:
            with open(a[path], "rb") as one, open(b[path], "rb") as two:
                if one.read() == two.read():
                    return None
            names = [n for n in only or () if all(n in tidy.functions(m.tree) for m in both_read(a[path], b[path])[1])]
            return (names, foreseen_against(a[path], b[path], names)) if names or not only else None
        except (SyntaxError, UnicodeDecodeError, ValueError, RecursionError, OSError) as error:
            return str(error)
    for path, found in zip(both, together.each(look, both)):
        if isinstance(found, str):
            records.append(unread(path, found))
            failed += 1
        elif found:
            ready.append((path, found[0]))
            ahead += found[1]
    if only and not ready:
        raise RuntimeError(f"no function {' or '.join(only)} in two files that differ")
    checker.prepare(ahead)
    for r in records:
        if r["verdict"] != "not read":
            print(f"-- {r['file']}: {r['why']}")

    def judge(item):
        """(the records, what is said), or None for an error, which comes again below"""
        said = []
        try:
            return against(a[item[0]], b[item[0]], item[1], checker, said.append), said
        except Exception:
            return None
    for (path, names), done in zip(ready, together.each(judge, ready)) if not getattr(checker, "evidence", None) else ((x, None) for x in ready):
        print(f"-- {path}", flush=True)
        if done:
            records += [{"file": path, **r} for r in done[0]]
            for record in done[1]:
                say(record)
            continue
        try:
            records += [{"file": path, **r} for r in against(a[path], b[path], names, checker, say)]
        except RecursionError:
            records.append(unread(path, "something in it is nested too deeply"))
            failed += 1
    return records, failed


def some(names, most=8):
    return ", ".join(names[:most]) + (f" and {len(names) - most:,} more" if len(names) > most else "")


def missing(args):
    """What has to be there first, and how to give it."""
    out = [f"{name} (no {command} on the PATH)" for name, command in (("Java", "java"), ("Rust", "rustc")) if not shutil.which(command)]
    if not args.tla or not os.path.isfile(args.tla):
        out.append("tla2tools.jar (" + (f"{args.tla} is no file; " if args.tla else "") + "give it with --tla or $TQ_TLA_JAR)")
    if args.rattle:
        if not os.path.isfile(os.path.join(args.rattle, "MODULE.bazel")):
            inner = os.path.join(args.rattle, "rattle")
            found = f"it is {inner}" if os.path.isfile(os.path.join(inner, "MODULE.bazel")) else "give it with --rattle or $TQ_RATTLE"
            out.append(f"the folder rattle/ of Rattle's repository ({args.rattle} is not it; {found})")
        if not shutil.which(args.bazel):
            out.append(f"Bazelisk (no {args.bazel} on the PATH; give it with --bazel or $TQ_BAZEL)")
    return out


def main(argv=None):
    if sys.stdout is None or sys.stderr is None:   # closed by who started it, as some schedulers do
        with open(os.devnull, "w", encoding="utf-8") as nowhere, contextlib.redirect_stdout(sys.stdout or nowhere), contextlib.redirect_stderr(sys.stderr or nowhere):
            return main(argv)
    env = os.environ.get
    parser = argparse.ArgumentParser(prog="tq debt", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", nargs="+", help="Python files, or folders of them")
    parser.add_argument("--against", metavar="NEW", help="check this version of the file or the folder, instead of a rewrite of tq's own")
    parser.add_argument("--function", action="append", help="only this function (may be repeated)")
    parser.add_argument("--write", action="store_true", help="change the file, for the functions that are proved")
    parser.add_argument("--width", type=int, help="the longest line to write (that of the project's black, ruff or flake8, or else 100)")
    parser.add_argument("--skip", action="append", metavar="WORDS",
                        help="leave the control-flow debt alone whose name has these words, such as 'else after' (may be repeated)")
    parser.add_argument("--json", metavar="FILE", help="write the record of each function here")
    parser.add_argument("--evidence", metavar="DIR", help="keep the TLA+ modules and the Rattle crates here")
    parser.add_argument("--tla", default=env("TQ_TLA_JAR"), metavar="JAR", help="tla2tools.jar ($TQ_TLA_JAR)")
    parser.add_argument("--rattle", default=env("TQ_RATTLE"), metavar="DIR", help="the folder rattle/ of Rattle's repository, built ($TQ_RATTLE)")
    parser.add_argument("--bazel", default=env("TQ_BAZEL", "bazelisk"), help="bazelisk ($TQ_BAZEL)")
    parser.add_argument("--workspace", default=env("TQ_RATTLE_WORKSPACE", os.path.expanduser("~/.cache/tq/rattle")), metavar="DIR",
                        help="where Bazel builds; keep it, as the first build takes about 25 minutes ($TQ_RATTLE_WORKSPACE)")
    parser.add_argument("--root", default=env("TQ_BAZEL_ROOT"), metavar="DIR", help="Bazel's output root ($TQ_BAZEL_ROOT)")
    args = parser.parse_args(argv)
    if args.against and len(args.file) != 1:
        parser.error("--against goes with one file or folder")
    if args.against and os.path.isdir(args.file[0]) != os.path.isdir(args.against):
        parser.error("--against goes with two files or with two folders")
    if args.against and args.write:
        parser.error("--write goes with tq's own rewrites; NEW is already written")
    if args.json:   # now, and not once all is proved and written
        try:
            open(args.json, "a", encoding="utf-8").close()
        except OSError as error:
            parser.error(f"--json: {error}")
    for out in (sys.stdout, sys.stderr):   # a terminal that can't show a name is no reason to stop
        if hasattr(out, "reconfigure"):
            out.reconfigure(errors="backslashreplace")
    args.tla, args.rattle, args.workspace, args.root = (p and os.path.expanduser(p) for p in (args.tla, args.rattle, args.workspace, args.root))
    lacks = missing(args)
    if lacks:
        print("tq debt needs " + ", ".join(lacks) + ".  How to set it up: docs/DEBT.md in its repository", file=sys.stderr)
        return 2

    def say(r):
        print(f"{r['verdict']:<12} {r['function']}" + (f": {r['why']}" if r["why"] else ""))
        for line in ([f"debt: {'; '.join(r['debt'])}"] if r.get("debt") else []) + ([f"TLC: {r['bounded']}"] if r.get("bounded") else []) \
                + [f"assumes: {a}" for a in r.get("assumes", [])]:
            print(f"{'':<13}{line}")
        sys.stdout.flush()

    many = len(args.file) > 1 or os.path.isdir(args.file[0])
    KNOWN.clear()
    NAMED[:] = [f if os.path.isdir(f) else os.path.dirname(os.path.abspath(f)) for f in args.file]
    if len(NAMED) > 1:
        NAMED.append(os.path.commonpath([os.path.realpath(f) for f in NAMED]))
    quiet = lambda r: None if many and r["verdict"] in ("clean", "not covered") and not r.get("debt") else say(r)   # noqa: E731
    records, failed, long, odd, idle = [], 0, [], [], []
    try:
        prover = rattle.Prover(args.rattle, args.bazel, args.workspace, args.root) if args.rattle else None
        checker = Checker(args.tla, prover, args.evidence)
        if args.against and many:
            records, failed = folders_against(args.file[0], args.against, args.function, checker, say)
        elif args.against:
            records = against(args.file[0], args.against, args.function, checker, say)
        else:   # the proofs that are needed, together
            paths = list(python_files(args.file))

            def look(path):
                try:
                    return foreseen(unix(source(path)[0])[0], args.function, args.width or line_length(path), args.skip or ())
                except (SyntaxError, UnicodeDecodeError, ValueError, RecursionError, OSError):
                    return []   # said below
            checker.prepare([piece for found in together.each(look, paths) for piece in found])

            def tidy_up(path):
                """What the loop below needs for a file: (its text, what clean() gives and says, too_long()), or None to have it done there.
                That is for errors, and for files where the result depends on what is in others, which may change on the way."""
                asked, said = ELSEWHERE[0], []
                try:
                    raw, encoding = source(path)
                    text, width = unix(raw)[0], args.width or line_length(path)
                    now, found = clean(path, text, args.function, checker, said.append, width, args.skip or ())
                    return None if ELSEWHERE[0] > asked else ((raw, encoding), now, found, said, too_long(now, args.function, width, args.skip or ()))
                except Exception:
                    return None
        for path, done in () if args.against else zip(paths, together.each(tidy_up, paths)) if many and not args.evidence else ((p, None) for p in paths):
            try:
                raw, encoding = source(path)
                text, end = unix(raw)
                Module(text)
            except (SyntaxError, UnicodeDecodeError, ValueError, RecursionError, OSError) as error:
                records.append(unread(path, error))
                failed += 1
                continue
            if many:
                print(f"-- {path}", flush=True)
            try:
                if done and done[0] == (raw, encoding):
                    _, now, found, said, left = done
                    for record in said:
                        quiet(record)
                else:
                    width = args.width or line_length(path)
                    now, found = clean(path, text, args.function, checker, quiet, width, args.skip or ())
                    left = too_long(now, args.function, width, args.skip or ())
            except RecursionError:
                records.append(unread(path, "something in it is nested too deeply"))
                failed += 1
                continue
            records += [{"file": path, **r} for r in found]
            odd += [path] if tidy.odd_layout(text) else []
            long += [f"{path}: {name}" if many else name for name in left]
            if now != text:
                idle += [f"{path}: {name}" if many else name for name in left_over(text, now)]
                if not (many and args.write):
                    print("\n" + "".join(difflib.unified_diff(text.splitlines(True), now.splitlines(True), path, path)), end="")
                if args.write:
                    try:
                        if source(path) != (raw, encoding):
                            raise OSError("it changed in the meantime")
                        replace(path, now.replace("\n", end).encode(encoding))
                        print(f"\nwritten to {path}")
                    except (OSError, SyntaxError, ValueError) as error:
                        records.append(unread(path, error, "not written"))
                        failed += 1
    except (RuntimeError, OSError, SyntaxError, UnicodeDecodeError, ValueError, subprocess.SubprocessError) as error:
        print(f"tq debt: {error}", file=sys.stderr)
        return 2
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2)
            handle.write("\n")
    verdicts = {r["verdict"] for r in records}
    counts = ", ".join(f"{sum(r['verdict'] == v for r in records)} {v}" for v in ("proved", "different", "not proved", "not covered", "clean") if v in verdicts)
    for v in ("not read", "not written"):
        if v in verdicts:
            n = sum(r["verdict"] == v for r in records)
            counts += f"{', ' * bool(counts)}{n} file{'s' * (n > 1)} {v}"
    print(f"\n{counts or 'no function changed'}")
    linked = [] if args.against else list(python_files([p for p in args.file if os.path.isdir(p)], True))
    for what in READERS if args.against else ():
        count = sum(r["verdict"] == "proved" and any(a.startswith("nothing reads its ") and what in a for a in r.get("assumes", ())) for r in records)
        readers = who_reads(project(os.path.abspath(args.file[0] if many else os.path.dirname(os.path.abspath(args.file[0])))), what) if count else ()
        if readers:
            print(f"{count} proved if nothing reads the {what} that changed, but some of the project reads such: " + some(readers))
    if linked:
        print("left alone, as they are links to other files: " + some(linked))
    if odd:
        print("control flow left alone, as the file has form feeds, mixed line ends, or both tabs and spaces before its blocks: " + some(odd))
    if idle:
        print("flags that their own file no longer uses, left there as something outside the project may read them: " + some(idle))
    if long:
        print(f"left alone, as a line would be longer than {args.width or 'the line length of the project'} (see --width): " + some(long))
    return 1 if "different" in verdicts else 2 if failed else 3 if verdicts & {"not proved", "not covered"} else 0
