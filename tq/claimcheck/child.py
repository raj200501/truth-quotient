"""The sandbox process: load both versions, search for an input on which they differ.

Reads one job (JSON) on stdin and writes one result (JSON) on the stdout it was
given; the code under test sees stdout and stderr pointed at /dev/null.
"""
import ast
import decimal
import json
import math
import os
import sys
import time
import types
import unicodedata

from . import runtime
from .runtime import Construct, EnumPick, OMIT, Outcome, World, call, close, describe, loose, same_items, unordered
from .stubs import TOUCHED

WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
BLOCKED_EVENTS = {
    "os.system", "os.fork", "os.forkpty", "os.kill", "os.killpg", "os.remove", "os.rmdir", "os.rename",
    "os.replace", "os.mkdir", "os.chmod", "os.chown", "os.link", "os.symlink", "os.truncate", "os.utime",
    "os.putenv", "os.unsetenv", "os.chroot", "os.setuid", "os.setgid", "os.add_dll_directory", "os.startfile",
    "pty.spawn", "builtins.input", "webbrowser.open", "sqlite3.connect", "ftplib.connect", "smtplib.connect",
    "poplib.connect", "imaplib.open", "telnetlib.Telnet.open", "nntplib.connect", "http.client.connect",
    "urllib.Request", "mmap.__new__", "msvcrt.locking", "sys._current_frames", "resource.setrlimit", "resource.prlimit",
}
BLOCKED_PREFIXES = ("socket.", "subprocess.", "ctypes.", "os.exec", "os.spawn", "os.posix_spawn", "shutil.", "winreg.", "_winapi.")


def audit(event, args):
    if event == "open":
        path, mode, flags = (list(args) + [None, None, None])[:3]
        if (isinstance(mode, str) and any(c in mode for c in "wax+")) or (isinstance(flags, int) and flags & WRITE_FLAGS):
            runtime.SANDBOX_BLOCKS.append(f"open for writing {path!r}"[:120])
            raise PermissionError("blocked by the checker's sandbox: writing files")
        return
    if event in BLOCKED_EVENTS or event.startswith(BLOCKED_PREFIXES):
        runtime.SANDBOX_BLOCKS.append(event)
        raise PermissionError(f"blocked by the checker's sandbox: {event}")


# -- turning inputs back into source ----------------------------------------------

def to_src(value, world=None):
    if value is OMIT:
        return None
    if isinstance(value, Construct):
        parts = [to_src(a, world) for a in value.args] + [f"{k}={to_src(v, world)}" for k, v in value.kwargs.items() if v is not OMIT]
        return f"{value.qualname}({', '.join(parts)})"
    if isinstance(value, EnumPick):
        if world is not None:
            try:
                members = list(world.resolve(value.module, value.qualname))
                return f"{value.qualname}.{members[value.index % len(members)].name}"
            except Exception:
                pass
        return f"list({value.qualname})[{value.index}]"
    if isinstance(value, float):
        if math.isnan(value):
            return "float('nan')"
        if math.isinf(value):
            return "float('inf')" if value > 0 else "float('-inf')"
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(to_src(v, world) for v in value) + "]"
    if isinstance(value, tuple):
        inner = ", ".join(to_src(v, world) for v in value)
        return f"({inner},)" if len(value) == 1 else f"({inner})"
    if isinstance(value, frozenset):
        return "frozenset({" + ", ".join(sorted(to_src(v, world) for v in value)) + "})" if value else "frozenset()"
    if isinstance(value, set):
        return "{" + ", ".join(sorted(to_src(v, world) for v in value)) + "}" if value else "set()"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{to_src(k, world)}: {to_src(v, world)}" for k, v in value.items()) + "}"
    if isinstance(value, types.SimpleNamespace):
        return "types.SimpleNamespace(" + ", ".join(f"{k}={to_src(v, world)}" for k, v in vars(value).items()) + ")"
    if isinstance(value, types.FunctionType) and value.__name__ == "<lambda>":
        return "(lambda *a, **k: None)" if value.__code__.co_flags & 0x04 else "(lambda x: x)"
    if isinstance(value, types.BuiltinFunctionType) or value in (str, bool):
        return getattr(value, "__name__", repr(value))
    text = repr(value)
    module = type(value).__module__
    if module in ("decimal", "pathlib", "fractions", "uuid") and not text.startswith(module):
        return f"{module}.{text}"
    return text


def call_src(name, call_input, world=None):
    parts = [to_src(a, world) for a in call_input["args"] if a is not OMIT]
    parts += [f"{k}={to_src(v, world)}" for k, v in call_input["kwargs"].items() if v is not OMIT]
    head = name
    if call_input.get("self") is not None:
        head = f"{to_src(call_input['self'], world)}.{name.split('.')[-1]}"
    return f"{head}({', '.join(parts)})"


# -- comparing two outcomes ---------------------------------------------------------

EXCLUDED = ("unavailable", "invalid", "timeout")


def grade(part, a, b):
    """How much a difference in one part (the value, or the arguments' state) matters."""
    if close(a, b):
        return "minor", f"{part}: floating-point rounding"
    if unordered(a) == unordered(b):
        return "minor", f"{part}: dict order only"
    if loose(a, mappings=False) == loose(b, mappings=False):
        return "minor", f"{part}: private attributes only"
    if loose(a) == loose(b):
        return "minor", f"{part}: mapping type only (== holds)"
    if same_items(a, b):
        return "strong", f"{part}: same items, different order"
    return "strong", part


def compare(old, new):
    """(tier, class).  Tiers: same, strong, weak, minor, excluded."""
    if old.kind in EXCLUDED or new.kind in EXCLUDED:
        return "excluded", f"{old.kind}/{new.kind}"
    if old.blocked or new.blocked:
        return "excluded", "sandbox"
    if old.kind == "return" and new.kind == "return":
        if old.value == new.value and old.state == new.state:
            return "same", None
        grades = []
        if old.value != new.value:
            grades.append(grade("value", old.value, new.value))
        if old.state != new.state:
            grades.append(grade("mutation", old.state, new.state))
        strong = [g for g in grades if g[0] == "strong"]
        return strong[0] if strong else grades[0]
    if old.kind == "return" and new.kind == "raise":
        return "strong", "new raises"
    if old.kind == "raise" and new.kind == "return":
        return "weak", "old raised, new returns"
    if old.error == new.error:
        return "same", None
    return "weak", "different exception"


def judge(old_world, new_world, control_world, targets, inputs, seconds):
    """Run both versions on one input and grade the difference.

    A strong difference counts only if the old version, run again in a fresh
    copy of itself (the control), repeats its first result.  All three runs'
    objects stay alive until the verdict, so no run reuses another's memory
    addresses: a result that depends on id() or on memory layout differs between
    the two old runs and is set aside as nondeterministic.  `inputs` is a call
    input (built afresh for each run) or a function from a world to a call input.
    """
    make = inputs if callable(inputs) else (lambda world: inputs)
    old = call(old_world, targets["old"], make(old_world), seconds)
    new = call(new_world, targets["new"], make(new_world), seconds)
    tier, kind = compare(old, new)
    if tier == "strong":
        again = call(control_world, targets["old"], make(control_world), seconds)
        if compare(old, again)[0] != "same":
            tier, kind = "excluded", "nondeterministic"
        again.keep = None
    old.keep = new.keep = None
    return old, new, tier, kind


EDGE_TEXT = {"Cs": "lone surrogate", "Co": "private-use character", "Cn": "unassigned character"}


def unusual(value, out=None, depth=0):
    """Reasons an input is an edge case rather than an ordinary value (empty for ordinary inputs)."""
    out = set() if out is None else out
    if depth > 6 or value is None or value is OMIT:
        return out
    if isinstance(value, bool):
        return out
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            out.add("nan or infinite float")
    elif isinstance(value, int):
        if abs(value) >= 2 ** 63:
            out.add("integer beyond 64 bits")
    elif isinstance(value, str):
        for ch in value[:500]:
            category = unicodedata.category(ch)
            if category in EDGE_TEXT:
                out.add(EDGE_TEXT[category])
            elif category == "Cc" and ch not in "\t\n\r":
                out.add("control character")
    elif isinstance(value, decimal.Decimal):
        if not value.is_finite():
            out.add("nan or infinite decimal")
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in list(value)[:100]:
            unusual(item, out, depth + 1)
    elif isinstance(value, dict):
        for k, v in list(value.items())[:100]:
            unusual(k, out, depth + 1)
            unusual(v, out, depth + 1)
    elif isinstance(value, Construct):
        for item in list(value.args) + list(value.kwargs.values()):
            unusual(item, out, depth + 1)
    elif isinstance(value, types.SimpleNamespace):
        for item in vars(value).values():
            unusual(item, out, depth + 1)
    return out


def input_notes(call_input):
    out = set()
    for part in (call_input.get("args", []), call_input.get("kwargs", {}), call_input.get("self")):
        unusual(part, out)
    return sorted(out)


# -- coverage of changed lines --------------------------------------------------------

class Coverage:
    TOOL = 4

    def __init__(self, tracked, free=None):
        self.tracked = tracked            # filename -> set of changed lines
        self.free = free or {}            # filename -> lines that run once, not per call (signature, decorators)
        self.ever = {f: set() for f in tracked}
        self.now = set()
        self.enabled = False
        monitoring = getattr(sys, "monitoring", None)
        if monitoring is None or not tracked:
            return
        try:
            monitoring.use_tool_id(self.TOOL, "claimcheck")
        except ValueError:
            monitoring.free_tool_id(self.TOOL)
            monitoring.use_tool_id(self.TOOL, "claimcheck")
        monitoring.register_callback(self.TOOL, monitoring.events.LINE, self._line)
        self.enabled = True

    def watch(self, worlds):
        if not self.enabled:
            return
        seen = set()
        for world in worlds:
            for module in world.modules.values():
                for value in list(vars(module).values()):
                    for code in codes(value, seen):
                        if code.co_filename in self.tracked:
                            sys.monitoring.set_local_events(self.TOOL, code, sys.monitoring.events.LINE)

    def _line(self, code, line):
        self.now.add((code.co_filename, line))
        return sys.monitoring.DISABLE

    def start(self):
        self.now = set()
        if self.enabled:
            sys.monitoring.restart_events()

    def stop(self):
        hits = 0
        ran = set()
        for filename, line in self.now:
            ran.add(filename)
            changed = self.tracked.get(filename)
            if changed and line in changed:
                hits += 1
                self.ever[filename].add(line)
        for filename in ran:
            free = self.free.get(filename)
            if free and filename in self.tracked:
                self.ever[filename] |= free & self.tracked[filename]
        return hits

    def unreached_versions(self):
        """Versions with changed lines of which no input ran a single one."""
        return [f for f, lines in self.tracked.items() if lines and not self.ever[f]]

    def report(self):
        return {f: {"changed": len(lines), "reached": len(self.ever[f]), "unreached": sorted(lines - self.ever[f])[:50]}
                for f, lines in self.tracked.items()}


def codes(value, seen, depth=0):
    if depth > 3 or id(value) in seen:
        return
    seen.add(id(value))
    if isinstance(value, (staticmethod, classmethod)):
        value = value.__func__
    if isinstance(value, property):
        for part in (value.fget, value.fset, value.fdel):
            if part is not None:
                yield from codes(part, seen, depth + 1)
        return
    wrapped = getattr(value, "__wrapped__", None) if not isinstance(value, type) else None
    if wrapped is not None and not runtime.is_stub(wrapped):
        yield from codes(wrapped, seen, depth + 1)
    if isinstance(value, types.FunctionType):
        stack = [value.__code__]
        while stack:
            code = stack.pop()
            yield code
            stack.extend(c for c in code.co_consts if isinstance(c, types.CodeType))
    elif isinstance(value, type) and not runtime.is_stub(value):
        for member in list(vars(value).values()):
            yield from codes(member, seen, depth + 1)


# -- the search ---------------------------------------------------------------------------

def literal_input(spec):
    return {"args": [ast.literal_eval(s) for s in spec.get("args", [])],
            "kwargs": {k: ast.literal_eval(v) for k, v in spec.get("kwargs", {}).items()},
            "self": None}


class Search:
    def __init__(self, job):
        self.job = job
        self.budget = job.get("budget", {})
        self.timeout = float(self.budget.get("call_timeout", 1.0))
        self.counts = {"examples": 0, "same": 0, "strong": 0, "weak": 0, "minor": 0, "excluded": 0, "old_returned": 0}
        self.excluded = {}
        self.weak = []
        self.minor = []
        self.found = None
        self.fallback = None     # first strong difference that looked at a stand-in for missing code

    def setup(self):
        job = self.job
        real = job.get("real_packages", [])
        self.old = World(job["old"], "old", real)
        self.new = World(job["new"], "new", real)
        self.control = World(job["old"], "ctl", real)
        self.targets = {"old": job["target_old"], "new": job["target_new"]}
        problems = []
        for tag, world in (("old", self.old), ("new", self.new)):
            target = self.targets[tag]
            try:
                runtime.timeout  # noqa
                with runtime.timeout(20.0):
                    value = world.resolve(target["module"], target["qualname"])
                if runtime.is_stub(value):
                    problems.append(f"{tag}: {target['qualname']} could not be defined ({value._stub_name if hasattr(value, '_stub_name') else 'unavailable'})")
            except BaseException as error:
                if isinstance(error, KeyboardInterrupt):
                    raise
                problems.append(f"{tag}: could not load {target['qualname']}: {describe(error)}")
        tracked, free = {}, {}
        for tag, world in (("old", self.old), ("new", self.new)):
            path = self.targets[tag]["path"]
            tracked[world.filename(path)] = set(job.get("changed_lines", {}).get(tag, []))
            free[world.filename(path)] = set(job.get("signature_lines", {}).get(tag, []))
        self.coverage = Coverage({f: lines for f, lines in tracked.items() if lines}, free)
        self.coverage.watch([self.old, self.new])
        return problems

    def run_one(self, call_input):
        self.counts["examples"] += 1
        self.coverage.start()
        old, new, tier, kind = judge(self.old, self.new, self.control, self.targets, call_input, self.timeout)
        hits = self.coverage.stop()
        self.counts[tier] += 1
        if tier == "excluded":
            self.excluded[kind] = self.excluded.get(kind, 0) + 1
        if old.kind == "return":
            self.counts["old_returned"] += 1
        record = {"tier": tier, "class": kind, "old": old, "new": new, "hits": hits,
                  "reached": sorted(set(old.reached + new.reached))[:5]}
        if tier == "weak" and len(self.weak) < 3:
            self.weak.append(self.describe(call_input, record))
        if tier == "minor" and len(self.minor) < 3:
            self.minor.append(self.describe(call_input, record))
        return record

    def describe(self, call_input, record):
        name = self.targets["old"]["qualname"]
        return {"call": call_src(name, call_input, self.old), "class": record["class"],
                "old": record["old"].summary(), "new": record["new"].summary()}

    def explicit(self):
        for spec in self.job.get("explicit", []):
            try:
                call_input = literal_input(spec)
            except (ValueError, SyntaxError):
                continue
            record = self.run_one(call_input)
            if record["tier"] == "strong":
                if not record["reached"]:
                    return call_input, record
                if self.fallback is None:
                    self.fallback = (call_input, record)
        return None

    def hypothesis(self, edge=False):
        """Search for a strong difference.  Ordinary inputs first; edge cases (NaN, lone
        surrogates, control characters, huge integers) only in the second, smaller phase.
        In the first phase a difference that looked at a stand-in for missing code is
        kept aside and the search goes on for one that did not."""
        from hypothesis import HealthCheck, Phase, Verbosity, given, reject, settings, target
        from hypothesis.errors import Flaky, HypothesisException, Unsatisfiable
        from .strategies import input_strategy

        class Diverged(Exception):
            pass

        strategy = input_strategy(self.job["params"], self.job.get("self"), self.job.get("seeds", {}), edge=edge)
        found = []
        start = time.monotonic()
        seconds = float(self.budget.get("seconds", 10))
        examples = int(self.budget.get("max_examples", 200))
        if edge:
            seconds *= 0.35
            examples = max(30, examples // 3)

        def prop(call_input):
            if time.monotonic() - start > seconds:
                reject()
            record = self.run_one(call_input)
            if edge:
                self.counts["edge_examples"] = self.counts.get("edge_examples", 0) + 1
            target(float(record["hits"]), label="changed lines reached")
            if record["tier"] == "strong":
                if record["reached"] and not edge:
                    if self.fallback is None:
                        self.fallback = (call_input, record)
                    return
                found.append((call_input, record))
                raise Diverged(record["class"])

        test = settings(max_examples=examples, deadline=None, database=None,
                        derandomize=True, suppress_health_check=list(HealthCheck), verbosity=Verbosity.quiet,
                        phases=[Phase.explicit, Phase.generate, Phase.target, Phase.shrink],
                        report_multiple_bugs=False, print_blob=False)(given(strategy)(prop))
        note = None
        try:
            test()
        except Diverged:
            pass
        except Flaky:
            note = "flaky: a difference did not repeat"
        except Unsatisfiable:
            note = "no input could be generated"
        except HypothesisException as error:
            note = f"search stopped: {describe(error)}"
        return (found[-1] if found else None), note

    def confirm(self, call_input):
        """Re-run on fresh copies of both versions, three times."""
        real = self.job.get("real_packages", [])
        outcomes = []
        for attempt in range(3):
            old_world = World(self.job["old"], f"o{attempt}", real)
            new_world = World(self.job["new"], f"n{attempt}", real)
            control = World(self.job["old"], f"c{attempt}", real)
            old, new, tier, kind = judge(old_world, new_world, control, self.targets, call_input, self.timeout)
            outcomes.append(((tier, kind), (old.kind, repr(old.value), old.error), (new.kind, repr(new.value), new.error)))
        stable = all(o == outcomes[0] for o in outcomes) and outcomes[0][0][0] == "strong"
        return stable, outcomes[0][0]

    def run(self):
        started = time.monotonic()
        problems = self.setup()
        result = {"load": {tag: {"failed": w.failures[:20], "stripped_decorators": w.stripped[:20], "stubbed": sorted(set(w.stubbed))[:30]}
                           for tag, w in (("old", self.old), ("new", self.new))}}
        if problems:
            result.update(status="unknown", reason="; ".join(problems))
            return self.finish(result, started)
        hit = self.explicit()
        note = None
        phase = "explicit"
        if hit is None:
            hit, note = self.hypothesis()
            phase = "ordinary inputs"
        if hit is None:
            hit, edge_note = self.hypothesis(edge=True)
            phase = "edge inputs"
            note = note or edge_note
        if hit is None and self.fallback is not None:
            hit = self.fallback
            phase = "ordinary inputs (looked at missing code)"
        if note:
            result["note"] = note
        if hit is not None:
            call_input, record = hit
            stable, verdict = self.confirm(call_input)
            name = self.targets["old"]["qualname"]
            result["counterexample"] = {
                "call": call_src(name, call_input, self.old),
                "class": record["class"],
                "old": record["old"].summary(),
                "new": record["new"].summary(),
                "stable": stable,
                "phase": phase,
                "reached_missing_code": record["reached"],
                "input_notes": input_notes(call_input),
                "input": {"args": [to_src(a, self.old) for a in call_input["args"] if a is not OMIT],
                          "kwargs": {k: to_src(v, self.old) for k, v in call_input["kwargs"].items() if v is not OMIT},
                          "self": to_src(call_input["self"], self.old) if call_input.get("self") is not None else None},
            }
            result["status"] = "counterexample" if stable else "unknown"
            if not stable:
                result["reason"] = "a difference was found but did not repeat on fresh copies (nondeterministic)"
        elif self.counts["same"] + self.counts["weak"] + self.counts["minor"] == 0:
            result["status"] = "unknown"
            reasons = ", ".join(f"{k}: {v}" for k, v in sorted(self.excluded.items(), key=lambda kv: -kv[1])[:4])
            result["reason"] = f"no input ran to completion in both versions ({reasons or 'no inputs'})"
        else:
            unreached = self.coverage.unreached_versions() if self.coverage.enabled else []
            if unreached:
                result["status"] = "unknown"
                result["reason"] = "no input ran any changed line (" + ", ".join(sorted(unreached)) + "); the change was not exercised"
            else:
                result["status"] = "no_difference"
                if not self.coverage.enabled:
                    result["note"] = "line coverage unavailable on this Python; changed lines may not have run"
        return self.finish(result, started)

    def finish(self, result, started):
        result["counts"] = self.counts
        result["excluded"] = self.excluded
        result["weak"] = self.weak
        result["minor"] = self.minor
        result["coverage"] = self.coverage.report() if hasattr(self, "coverage") else {}
        result["seconds"] = round(time.monotonic() - started, 3)
        return result


def main():
    job = json.loads(sys.stdin.read())
    results = os.fdopen(os.dup(1), "w")
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    sys.stdout = open(os.devnull, "w")
    sys.stderr = sys.stdout
    sys.setrecursionlimit(4000)
    import hypothesis  # noqa: F401  (imported before the audit hook is installed)
    from . import strategies  # noqa: F401
    if job.get("sandbox", True):
        sys.addaudithook(audit)
    try:
        result = Search(job).run()
    except BaseException as error:  # the harness itself failed
        result = {"status": "unknown", "reason": f"checker error: {describe(error)}"}
    results.write(json.dumps(result, default=repr))
    results.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
