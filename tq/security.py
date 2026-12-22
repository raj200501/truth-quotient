"""Security track: Merkle scope -> file sinks -> exploit or Lean proof -> proved fix.

The same loop as the optimization track, with a stated safety property in place
of a reference implementation. The property here is path containment: the file
the OS opens lies under the function's base directory. For every `open(...)`
call the reader can model, the result is one of:

- ``proved``: Lean checks that, under the function's own guards, every input
  keeps the opened file under the base (for a base parameter, any clean
  absolute base);
- ``vulnerable``: running the extracted function finds an input that opens a
  file outside the base; Lean also checks the escape on the model;
- ``unknown``: outside the modeled subset, or neither a proof rule nor a bounded
  counterexample applies.

For a vulnerable sink, a guarded fix is synthesized, re-analyzed, and must
itself receive a proof before it is offered (or applied with ``--apply``).
Repository modules are parsed, never imported; only validated function bodies
run, against a stub ``os`` and a recording ``open``.
"""
from __future__ import annotations

import argparse
import ast
import copy
from dataclasses import dataclass, field
import difflib
import itertools
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from types import SimpleNamespace

from . import certify as backend
from .merkle import compare, python_impact, snapshot_commit, snapshot_worktree
from .python_subset import SourceView, Unsupported

LIBRARY = backend.LEAN_DIR.joinpath("PathSafety.lean.inc").read_text()
DEFAULT_BASE = "/srv/data"

TRUST = [
    "The Python AST reader and the correspondence between os.path.join/normpath/realpath, str.startswith and the Lean "
    "segment model are trusted, not proved; a differential run compares them on every bounded input",
    "The opened file is the lexical normalization of the path passed to open: symlinks, hard links, mounts, "
    "case-insensitive file systems and time-of-check/time-of-use races are outside the model",
    "A base parameter is assumed to be a clean absolute path (no empty, '.' or '..' segments); a constant base is checked",
    "Only path containment at open() is covered: other sinks, other vulnerability classes, and whole-application "
    "security are not assessed",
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

    def __init__(self, node, constants):
        self.node, self.constants = node, constants
        self.arguments = [a.arg for a in node.args.posonlyargs + node.args.args]
        self.env = {}           # local name -> ("base",) | ("user",) | ("path", "raw"/"norm")
        self.base = None        # ("param", name) | ("const", value)
        self.user = None
        self.guards, self.dropped, self.sinks = [], [], []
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
            self.fail(f"Unknown name {node.id}", node)
        call = dotted(node.func) if isinstance(node, ast.Call) else None
        if call in JOIN_CALLS and len(node.args) == 2 and not node.keywords:
            return self.join(node.args[0], node.args[1], node, "posix")
        if call in NORM_CALLS and len(node.args) == 1 and not node.keywords:
            inner = self.string(node.args[0])
            if inner[0] != "path":
                self.fail("Normalization of a non-path value", node)
            return ("path", "norm")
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
        """Return the guards that hold when `if test: raise` does not raise."""
        if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
            out = []
            for value in test.values:
                out += self.rejection(value)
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
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
                if not node.args:
                    self.fail("open() without a path argument", node)
                value = self.string(node.args[0])
                if value[0] == "param":
                    self.fail("open() of an argument with no base directory", node)
                if value[0] != "path":
                    self.fail("open() of a value that is not a joined path", node)
                self.sinks.append(Sink(len(self.sinks), node.lineno, value[1], self.join_mode, list(self.guards), list(self.dropped),
                                       index, ast.unparse(node)))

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
                has_open = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open"
                               for n in ast.walk(statement.value))
                if has_open:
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
                if isinstance(statement, ast.With):
                    for item in statement.items:
                        self.find_sinks(item.context_expr, index)
                    if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open"
                           for s in statement.body for n in ast.walk(s)):
                        self.fail("open() nested inside a with-body", statement)
                else:
                    self.find_sinks(statement, index)
            else:
                self.fail(f"Unsupported statement {type(statement).__name__}", statement)
        return self


def module_constants(tree):
    out = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            out[node.targets[0].id] = node.value.value
    return out


def has_open(node):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open" for n in ast.walk(node))


def extract(tree, path, node, source_text):
    args = node.args
    if (isinstance(node, ast.AsyncFunctionDef) or node.decorator_list or args.vararg or args.kwarg
            or args.kwonlyargs or args.defaults):
        raise Unsupported("Only undecorated functions with plain positional arguments are modeled")
    constants = module_constants(tree)
    reader = Reader(node, constants).read()
    if not reader.sinks:
        raise Unsupported("open() call outside the modeled statements")
    if len(reader.sinks) > 1:
        raise Unsupported("More than one open() in a function is not modeled yet")
    if reader.user is None or reader.base is None:
        raise Unsupported("No untrusted argument joined onto a base directory")
    kind, value = reader.base
    extra = set(reader.arguments) - {reader.user} - ({value} if kind == "param" else set())
    if extra:
        raise Unsupported(f"Unmodeled arguments {sorted(extra)}")
    if kind == "const" and not clean_base(value):
        raise Unsupported(f"Constant base {value!r} is not a clean absolute path")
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


def compile_function(model, node=None):
    node = copy.deepcopy(node or model.node)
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
    """Run the real extracted body on bounded inputs; compare with the model."""
    function = function or compile_function(model, node)
    base_text = model.base_const or DEFAULT_BASE
    base = segments(base_text)
    seen = set()
    rows = {s.index: {"counterexample": None, "mismatches": []} for s in model.sinks}
    runs = inconclusive = 0
    for user in bounded_inputs(base):
        if user in seen:
            continue
        seen.add(user)
        runs += 1
        outcome, detail = run(function, model, base_text, user)
        if outcome == "error":
            inconclusive += 1
            continue
        for sink in model.sinks:
            row = rows[sink.index]
            allowed = all(m_guard(kind, arg, sink.join, base, user) for kind, arg in sink.guards)
            predicted = m_normalize(m_value(sink.value, sink.join, base, user))
            if outcome == "opened":
                actual = m_normalize(segments(posixpath.normpath(detail)) if detail.startswith("/") else [])
                if not sink.dropped_guards and not allowed:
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
    return {"runs": runs, "inconclusive": inconclusive, "sinks": rows}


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


def theorem_name(model, sink, suffix):
    stem = re.sub(r"[^A-Za-z0-9_]", "_", f"{model.path[:-3]}__{model.name}")
    return f"{stem}_open{sink.index}_{suffix}"


def sink_theorems(model, sink, counterexample):
    """Return (declaration, theorem name, status) for one sink.

    A proof states every modeled guard of the code as a hypothesis, so the theorem's
    precondition is exactly what the code checks (in the model) before open().
    """
    rule = proof_rule(sink)
    if rule:
        name = theorem_name(model, sink, "contained")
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
        name = theorem_name(model, sink, "escapes")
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


def synthesize_fix(model, sink):
    """Insert a separator-aware containment check on the normalized path before the sink."""
    node = copy.deepcopy(model.node)
    base_expr = (model.base_param if model.base_param else
                 next(k for k, v in model.constants.items() if v == model.base_const))
    target = node.body[sink.statement]
    calls = [n for n in ast.walk(target) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "open" and n.lineno == sink.line]
    if not calls:
        raise Unsupported("Cannot locate the sink to patch")
    original = calls[0].args[0]
    calls[0].args[0] = ast.Name(FIX_NAME, ast.Load())
    guard = ast.parse(
        f"{FIX_NAME} = os.path.realpath({ast.unparse(original)})\n"
        f"if not {FIX_NAME}.startswith(os.path.join({base_expr}, '')):\n"
        f"    raise PermissionError('path escapes the base directory')\n").body
    node.body[sink.statement:sink.statement] = guard
    ast.fix_missing_locations(node)
    return node


def text_edit(text, model, sink):
    """Edit only the sink statement's lines, preserving the rest of the file's formatting."""
    lines = text.splitlines(keepends=True)
    statement = model.node.body[sink.statement]
    calls = [n for n in ast.walk(statement) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "open" and n.lineno == sink.line]
    arg = calls[0].args[0]
    if arg.lineno != arg.end_lineno:
        raise Unsupported("Multi-line open() argument; patch not generated")
    row = arg.lineno - 1
    raw = lines[row].encode()
    original = raw[arg.col_offset:arg.end_col_offset].decode()
    lines[row] = (raw[:arg.col_offset] + FIX_NAME.encode() + raw[arg.end_col_offset:]).decode()
    indent = re.match(r"[ \t]*", lines[statement.lineno - 1]).group(0)
    base_expr = model.base_param or next(k for k, v in model.constants.items() if v == model.base_const)
    guard = [f"{indent}{FIX_NAME} = os.path.realpath({original})\n",
             f"{indent}if not {FIX_NAME}.startswith(os.path.join({base_expr}, '')):\n",
             f"{indent}    raise PermissionError('path escapes the base directory')\n"]
    lines[statement.lineno - 1:statement.lineno - 1] = guard
    return "".join(lines)


def same_function(text, name, node):
    tree = ast.parse(text)
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    return len(found) == 1 and ast.dump(found[0]) == ast.dump(ast.parse(ast.unparse(node)).body[0])


# --------------------------------------------------------------------- scan

def scope(root, base_ref, files):
    after = snapshot_worktree(root, exclusions=("data/",))
    if files:
        selected = sorted(files)
        changes = None
    elif base_ref:
        before = snapshot_commit(root, base_ref, exclusions=("data/",))
        changes = compare(before, after)
        changed = changes["added"] + changes["modified"]
        selected = python_impact(root, after, changed)["possibly_affected_python_paths"]
    else:
        changes = None
        selected = sorted(p for p in after.files if p.endswith(".py"))
    return after, changes, [p for p in selected if p.endswith(".py") and p in after.files]


def analyze(root, base_ref=None, files=None, functions=None, lean=None, output=Path("data/cache/security-check/latest"),
            apply=False):
    root = Path(root).resolve()
    snapshot, changes, selected = scope(root, base_ref, files)
    view = SourceView(root, snapshot)
    output.mkdir(parents=True, exist_ok=True)
    rows, declarations, names, fixes = [], [], [], {}
    for path in selected:
        try:
            raw = view.read(path)
            text = raw.decode()
            tree = ast.parse(raw, filename=path)
        except (Unsupported, SyntaxError, UnicodeDecodeError, ValueError) as exc:
            rows.append({"file": path, "function": None, "status": "unknown", "reason": str(exc)})
            continue
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not has_open(node):
                continue
            if functions and node.name not in functions:
                continue
            row = {"file": path, "function": node.name, "line": node.lineno}
            try:
                model = extract(tree, path, node, text)
                search = falsify(model)
            except Unsupported as exc:
                rows.append({**row, "status": "unknown", "reason": str(exc)})
                continue
            row.update({"base": model.base_const or f"parameter {model.base_param}",
                        "untrusted_argument": model.user_param, "bounded_runs": search["runs"],
                        "inconclusive_runs": search["inconclusive"], "sinks": []})
            for sink in model.sinks:
                found = search["sinks"][sink.index]
                entry = {"line": sink.line, "call": sink.expression, "value": sink.value, "join": sink.join,
                         "guards": [[k, a] for k, a in sink.guards], "unmodeled_guards": sink.dropped_guards}
                if found["mismatches"]:
                    entry.update(status="unknown", reason="Model and execution disagree", mismatches=found["mismatches"])
                    row["sinks"].append(entry)
                    continue
                decl, name, status = sink_theorems(model, sink, found["counterexample"])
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
            rows.append(row)
    proof_path = output / "Proof.lean"
    proof_path.write_text(lean_file(declarations, names))
    check = check_lean(proof_path, lean, names) if names else {"status": "checked", "theorems": {}}
    accepted = check.get("status") == "checked"
    for row in rows:
        for entry in row.get("sinks", []):
            if entry.get("theorem") and not accepted:
                entry["lean"] = "unchecked: " + check.get("reason", "unknown")
                if entry["status"] == "proved":
                    entry["status"] = "unknown"
            elif entry.get("theorem"):
                entry["lean"] = "checked"
            fix = entry.get("fix")
            if fix and fix.get("theorem"):
                fix["lean"] = "checked" if accepted else "unchecked"
                if not accepted:
                    fix["status"] = "unknown"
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
                (root / path).write_text(text)
                applied += done
    (output / "fixes.patch").write_text("".join(patches))
    statuses = [e["status"] for r in rows for e in r.get("sinks", [])] + [r["status"] for r in rows if "status" in r]
    report = {"property": "path containment at open(): the opened file lies under the function's base directory",
              "scope": {"worktree_root": snapshot.root, "base": base_ref, "changes": changes, "files": selected},
              "functions": rows, "lean": check, "applied_fixes": applied, "trusted": TRUST,
              "summary": {s: statuses.count(s) for s in ("proved", "vulnerable", "unknown")},
              "whole_application_secure": False}
    (output / "report.json").write_text(json.dumps(report, indent=1))
    (output / "report.txt").write_text(render(report))
    return report


def propose_fix(model, sink, text, declarations, names):
    imports_os = any(isinstance(n, ast.Import) and any(a.name == "os" and a.asname is None for a in n.names)
                     for n in ast.parse(text).body)
    if not imports_os:
        return {"status": "unknown", "reason": "The fix uses os.path, but the module does not import os"}
    node = synthesize_fix(model, sink)
    try:
        fixed_model = extract(ast.parse(text), model.path, node, text)
    except Unsupported as exc:
        return {"status": "unknown", "reason": f"Fixed function leaves the subset: {exc}"}
    fixed_model.constants = model.constants
    search = falsify(fixed_model, None, node)
    target = [s for s in fixed_model.sinks if s.line == sink.line or s.expression.startswith("open(" + FIX_NAME)]
    if not target:
        return {"status": "unknown", "reason": "Patched sink not found"}
    fixed_sink = target[0]
    found = search["sinks"][fixed_sink.index]
    if found["counterexample"] or found["mismatches"]:
        return {"status": "unknown", "reason": "Fix did not survive the bounded search", "search": found}
    stem_model = SimpleNamespace(path=model.path, name=model.name + "_fixed", base_const=model.base_const)
    decl, name, status = sink_theorems(stem_model, fixed_sink, None)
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
             + (f", changed since {report['scope']['base']}" if report['scope']['base'] else ", whole snapshot"),
             f"Lean: {report['lean'].get('status')}" + (f" ({report['lean'].get('reason')})" if report['lean'].get('reason') else ""),
             ""]
    for row in report["functions"]:
        head = f"{row['file']}:{row.get('line', '')} {row['function'] or ''}".rstrip()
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
                text += f"\n            fix: {fix.get('status')}" + (f" by {fix.get('theorem')}" if fix.get("theorem") else
                                                                         f" ({fix.get('reason')})")
            elif e["status"] == "proved":
                text += f"\n            {e['theorem']} via {e['rule']}"
            else:
                text += f"\n            {e.get('reason', 'no proof rule and no counterexample in the bounded search')}"
            if e.get("unmodeled_guards"):
                text += f"\n            unmodeled guards (dropped from the proof): {e['unmodeled_guards']}"
            lines.append(text)
    s = report["summary"]
    lines += ["", f"proved {s['proved']}, vulnerable {s['vulnerable']}, unknown {s['unknown']}",
              "Whole-application security: not assessed (always false).",
              f"Applied fixes: {', '.join(report['applied_fixes']) or 'none'}"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq security-check",
                                     description="Find or disprove path traversal at open() with Lean-checked results")
    parser.add_argument("--worktree", type=Path, default=Path("."))
    parser.add_argument("--base", help="Only changed/affected files since this commit (omit to scan the whole snapshot)")
    parser.add_argument("--file", action="append")
    parser.add_argument("--function", action="append")
    parser.add_argument("--output", type=Path, default=Path("data/cache/security-check/latest"))
    parser.add_argument("--lean")
    parser.add_argument("--apply", action="store_true", help="Write proved fixes into the worktree")
    args = parser.parse_args(argv)
    from .verify_change import find_lean
    try:
        report = analyze(args.worktree, args.base, args.file, args.function, find_lean(args.lean), args.output, args.apply)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"tq security-check: {exc}", file=sys.stderr)
        return 2
    print(render(report), end="")
    print(f"Artifacts: {args.output}")
    s = report["summary"]
    return 1 if s["vulnerable"] else 2 if s["unknown"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
