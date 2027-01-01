"""Both versions as one TLA+ module: TLC runs the old one, then the new one, on every small input, and compares."""
import os
import re
import subprocess
import tempfile

from .model import Unsupported, literals

STEPS = 150   # loop steps that a version gets; lists have at most 4 items
SETS = {"int": "Ints", "bool": "BOOLEAN", "list": "Lists"}


class Version:
    """One version as actions.  Its variables get a prefix; between two loop heads everything is one step."""

    def __init__(self, function, prefix, after):
        self.f, self.prefix, self.after = function, prefix, after
        self.params, self.labels, self.actions = dict(function.params), 0, []
        self.variables = [prefix + x for x in function.types if x not in self.params]
        self.hidden = []
        first = f"{prefix}start"
        self.first = first
        self.action(first, lambda: self.run(function.body, {}, [], None))

    def action(self, label, text):
        at = len(self.actions)
        self.actions.append(None)
        self.actions[at] = (label, text())

    def goto(self, label, env, more=""):
        return {"pc": f'"{label}"', **{self.prefix + x: v for x, v in env.items()}, **(more or {})}

    def finish(self, kind, value="0"):
        return self.leaf({"pc": f'"{self.after}"', f"{self.prefix}kind": f'"{kind}"', f"{self.prefix}value": value, "steps": "0"})

    def leaf(self, changes):
        return ("leaf", changes)

    def expr(self, e, env):
        """(text, the condition under which it raises IndexError or None)"""
        kind = e[0]
        if kind == "num":
            return f"({e[1]})" if e[1] < 0 else str(e[1]), None
        if kind == "bool":
            return str(e[1]).upper(), None
        if kind == "empty":
            return "<<>>", None
        if kind == "var":
            return self.name(e[1], env), None
        if kind == "len":
            return f"Len({self.name(e[1], env)})", None
        if kind == "at":
            xs = self.name(e[1], env)
            i, bad = self.expr(e[2], env)
            out = f"~({i} >= -Len({xs}) /\\ {i} < Len({xs}))"
            return f"At({xs}, {i})", f"({bad} \\/ {out})" if bad else out
        if kind == "not":
            a, bad = self.expr(e[1], env)
            return f"~({a})", bad
        a, bad1 = self.expr(e[-2], env)
        b, bad2 = self.expr(e[-1], env)
        if kind in ("and", "or"):
            sign = "/\\" if kind == "and" else "\\/"
            if bad2:   # the second part runs only if the first doesn't settle it
                bad2 = f"({a if kind == 'and' else f'~({a})'} /\\ {bad2})"
        else:
            sign = {"add": "+", "sub": "-"}.get(kind) or {"==": "=", "!=": "#"}.get(e[1], e[1])
        return f"({a} {sign} {b})", f"({bad1} \\/ {bad2})" if bad1 and bad2 else bad1 or bad2

    def name(self, x, env):
        return "p_" + x if x in self.params else env.get(x, self.prefix + x)

    def guarded(self, bad, then):
        return ("if", bad, self.finish("IndexError"), then) if bad else then

    def run(self, body, env, rest, loop):
        """The rest of the step: `body`, then the blocks in `rest`.  `loop` is (label, what follows the loop)."""
        if not body:
            if rest:
                (body, loop), *rest = rest
                return self.run(body, env, rest, loop)
            return self.leaf(self.goto(loop[0], env)) if loop else self.finish("none")
        s, more = body[0], body[1:]
        if s[0] == "return":
            if s[1] == ("none",):
                return self.finish("none")
            text, bad = self.expr(s[1], env)
            return self.guarded(bad, self.finish("value", text))
        if s[0] == "set":
            text, bad = self.expr(s[2], env)
            return self.guarded(bad, self.run(more, {**env, s[1]: text}, rest, loop))
        if s[0] == "append":
            text, bad = self.expr(s[2], env)
            return self.guarded(bad, self.run(more, {**env, s[1]: f"Append({self.name(s[1], env)}, {text})"}, rest, loop))
        if s[0] == "if":
            text, bad = self.expr(s[1], env)
            following = [(more, loop), *rest]
            return self.guarded(bad, ("if", text, self.run(s[2], env, following, loop), self.run(s[3], env, following, loop)))
        if s[0] == "continue":
            return self.leaf(self.goto(loop[0], env))
        if s[0] == "break":
            _, after, after_rest, after_loop = loop
            return self.run(after, env, after_rest, after_loop)
        self.labels += 1
        label = f"{self.prefix}loop{self.labels}"
        inner = (label, more, rest, loop)
        if s[0] == "while":
            def head():
                text, bad = self.expr(s[1], {})
                return self.guarded(bad, ("if", text, self.run(s[2], {}, [], inner), self.run(more, {}, rest, loop)))
            start = {}
        else:
            hidden, xs = f"{self.prefix}at{self.labels}", "p_" + s[2]
            self.hidden.append(hidden)

            def head():
                item = f"{xs}[{hidden}]" if s[0] == "each" else f"({hidden} - 1)"
                step = self.bump(self.run(s[3], {s[1]: item}, [], inner), hidden)
                return ("if", f"{hidden} <= Len({xs})", step, self.run(more, {}, rest, loop))
            start = {hidden: "1"}
        self.action(label, lambda: ("if", f"steps >= {STEPS}", self.finish("forever"), head()))
        return self.leaf(self.goto(label, env, start))

    def bump(self, tree, hidden):
        """Every way back to a loop's head also moves the loop on."""
        if tree[0] == "if":
            return ("if", tree[1], self.bump(tree[2], hidden), self.bump(tree[3], hidden))
        return ("leaf", {hidden: f"{hidden} + 1", **tree[1]})

    def text(self, tree, everything, looping, depth=2):
        pad = "  " * depth
        if tree[0] == "if":
            return (f"IF {tree[1]}\n{pad}THEN {self.text(tree[2], everything, looping, depth + 1)}\n"
                    f"{pad}ELSE {self.text(tree[3], everything, looping, depth + 1)}")
        changes = dict(tree[1])
        if looping:
            changes.setdefault("steps", "steps + 1")
        same = [v for v in everything if v not in changes]
        return "(" + " /\\ ".join([f"{v}' = {t}" for v, t in changes.items()] + ([f"UNCHANGED <<{', '.join(same)}>>"] if same else [])) + ")"


def module(old, new, ints, longest):
    versions = [Version(old, "old_", "new_start"), Version(new, "new_", "done")]
    params = [f"p_{p}" for p, _ in old.params]
    state = ["steps"]
    for v in versions:
        state += [f"{v.prefix}kind", f"{v.prefix}value", *v.variables, *v.hidden]
    everything = ["pc", *params, *state]
    lines = ["---- MODULE Debt ----", f"(* {old.name}, before and after.  Written by tq debt. *)", "EXTENDS Integers, Sequences", "",
             f"Ints == {{{', '.join(map(str, ints))}}}", f"MaxLen == {longest}", f"VARIABLES {', '.join(everything)}", f"vars == <<{', '.join(everything)}>>", "",
             "Lists == UNION {[1..n -> Ints] : n \\in 0..MaxLen}",
             "At(xs, i) == xs[IF i < 0 THEN Len(xs) + i + 1 ELSE i + 1]   \\* Python counts back from the end", "", "Init ==",
             '  /\\ pc = "old_start"', *(f"  /\\ p_{p} \\in {SETS[t]}" for p, t in old.params)]
    lines += [f'  /\\ {v} = ' + ('"none"' if v.endswith("_kind") and v in ("old_kind", "new_kind") else "0") for v in state]
    names = []
    for v in versions:
        for label, tree in v.actions:
            names.append(label)
            lines += ["", f"{label} ==", f'  /\\ pc = "{label}"', f"  /\\ {v.text(tree, everything, 'loop' in label)}"]
    lines += ["", "Next == " + " \\/ ".join(names), "Spec == Init /\\ [][Next]_vars", "",
              'Finishes == pc = "done" => old_kind # "forever" /\\ new_kind # "forever"',
              'Same == pc = "done" => old_kind = new_kind /\\ (old_kind = "value" => old_value = new_value)', "===="]
    return "\n".join(lines) + "\n"


def domain(old, new, constants=()):
    """(the ints, the longest list): the numbers around every one that the code mentions, and as long as is quick."""
    named = literals(old.body) | literals(new.body) | {c for c in constants if type(c) is int}
    count = [t for _, t in old.params]
    most = 12
    if set(count) <= {"int", "bool"}:   # without a list there is room for more
        fit = [n for n in range(min(5, max(2, len(named | {0}))), 201) if n ** count.count("int") * 2 ** count.count("bool") <= 15000]
        most = fit[-1] if fit else 5
    # What doesn't fit goes in this order: the last are the numbers beside those in the code.
    order = [0, *sorted(named, key=lambda n: (abs(n), n)), 1, -1, *sorted({n + d for n in named for d in (-1, 1)}, key=lambda n: (abs(n), n))]
    ints = list(dict.fromkeys(order))[:most]
    for longest in (4, 3, 2, 1):
        size = 1
        for t in count:
            size *= 2 if t == "bool" else len(ints) if t == "int" else sum(len(ints) ** n for n in range(longest + 1))
        if size <= 15000:
            return sorted(ints), longest
    raise Unsupported("too many inputs to try, even with short lists")


def value(text):
    text = text.strip()
    if text in ("TRUE", "FALSE"):
        return text == "TRUE"
    if text.startswith("<<"):
        return [int(n) for n in re.findall(r"-?\d+", text)]
    return int(text)


def check(jar, old, new, constants=(), java="java"):
    """{"holds", "why", "input", "old", "new", "inputs", "states", "results": [(arguments, old, new)], "module"}"""
    ints, longest = domain(old, new, constants)
    text = module(old, new, ints, longest)
    config = "SPECIFICATION Spec\nINVARIANT Finishes\nINVARIANT Same\nCHECK_DEADLOCK FALSE\n"
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Debt.tla", text), ("Debt.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run([java, "-XX:+UseParallelGC", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC",
                              "-workers", "auto", "-dump", "states", "Debt.tla"], cwd=folder, capture_output=True, text=True, timeout=600)
        finished = "Model checking completed. No error has been found." in run.stdout
        failed = re.search(r"Invariant (\w+) is violated", run.stdout)
        if not finished and not failed and re.search(r"TLC can't handle a number this big|Overflow when computing", run.stdout):
            raise Unsupported("it works with numbers over 32 bits, which TLC can't")
        if not finished and not failed:
            raise RuntimeError(f"TLC did not finish:\n{run.stdout[-1500:]}{run.stderr[-500:]}")
        out = {"holds": finished, "module": text, "config": config, "ints": ints, "longest": longest, "results": []}
        if finished:
            with open(os.path.join(folder, "states.dump"), encoding="utf-8") as handle:
                states = re.split(r"^State \d+:.*$", handle.read(), flags=re.M)
        else:
            states = [run.stdout[run.stdout.rfind("\nState "):].split("\n\n")[0]]
    for state in states:
        got = {k: " ".join(v.split()) for k, v in re.findall(r"^/\\ (\w+) = (.*?)(?=^/\\ |\Z)", state, re.M | re.S)}
        if got.get("pc") == '"done"':
            result = [(kind := got[f"{v}_kind"].strip('"'), value(got[f"{v}_value"]) if kind == "value" else None) for v in ("old", "new")]
            out["results"].append(([value(got[f"p_{p}"]) for p, _ in old.params], *result))
    size = 1
    for _, t in old.params:
        size *= 2 if t == "bool" else len(ints) if t == "int" else sum(len(ints) ** n for n in range(longest + 1))
    if finished and len(out["results"]) != size:
        raise RuntimeError(f"TLC reported {len(out['results'])} finished inputs of {size}")
    if failed:
        out["input"], out["old"], out["new"] = out["results"][0]
    out["states"] = int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", ""))
    return out


def shown(result):
    kind, got = result
    return {"value": repr(got), "none": "None", "forever": f"still running after {STEPS} loop steps"}.get(kind, f"raises {kind}")
