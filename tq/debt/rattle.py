"""Both versions as one Rattle crate.  The old version becomes a recursive spec, and each version is proved to return what
that spec says, for every input that fits an i64 and a machine's memory.  So the two agree wherever both are defined.

The proof is written here too, for functions with at most one loop over a list: at the head of the loop, the spec applied
to what is left of the list and to the variables' values is the spec applied to the whole list.  Rattle checks it, so a
mistake in this file can lose a proof but can't make a wrong one pass."""
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile

from .model import Mistranslated, Unsupported, MIRROR, always_leaves, parts, subexpressions, walk

RUST = {"int": "i64", "count": "usize", "bool": "bool", "list": "Vec<i64>", "opt": "Option<i64>"}
ANTT = {"int": "ℤ", "count": "ℕ", "bool": "Bool", "list": "List ℤ", "opt": "Option ℤ"}
NAMES = """from Prim.Native.Nat use ℕ, ◌*◌, ◌+◌, ◌≤◌
from RattleGenerated.Prelude use Bool, List, eqb, ltb, None, Option, Some, false, pos, true, ℤ, ◌&&◌, ◌||◌, ◌++◌, [], ◌∷◌
from RattleIntegers.Integer use eqb_ℤ, ltb_ℤ, negsuc
from native.List use drop, length
from std.Bool use cond, not
"""


def replace(body, change):
    """The body with `change` applied to every expression, from the inside out."""
    def deep(e):
        return change(tuple(deep(p) if isinstance(p, tuple) else p for p in e))
    return [tuple(replace(p, change) if isinstance(p, list) else deep(p) if isinstance(p, tuple) else p for p in s) for s in body]


def without_continue(body):
    for i, s in enumerate(body):
        if s[0] in ("return", "continue"):
            return body[:i] + ([s] if s[0] == "return" else [])
        if s[0] == "if" and any(t[0] == "continue" for t in walk([s])):
            rest = body[i + 1:]
            return body[:i] + [("if", s[1], without_continue(s[2] + rest), without_continue(s[3] + rest))]
    return body


def live(body, after):
    """The variables whose values the body needs, given those needed after it."""
    after = set(after)
    for s in reversed(body):
        reads = {e[1] for p in parts(s) for e in subexpressions(p) if e[0] == "var"}
        if s[0] == "return":
            after = reads
        elif s[0] == "if":
            after = live(s[2], after) | live(s[3], after) | reads
        elif s[1] in after:
            after = after | reads if s[0] == "append" else (after - {s[1]}) | reads
    return after


def assigned(body):
    return [s[1] for s in walk(body) if s[0] in ("set", "append")]


def straight(body):
    """The body with `if c: return True`, `return False` as `return c`.  A test is always a bool here."""
    out = []
    for i, s in enumerate(body):
        if s[0] == "if":
            s = ("if", s[1], straight(s[2]), straight(s[3]))
            other = s[3] or straight(body[i + 1:])
            for yes, no, answer in ((True, False, s[1]), (False, True, ("not", s[1]))):
                if s[2] == [("return", ("bool", yes))] and other == [("return", ("bool", no))]:
                    return [*out, ("return", answer)]
        out.append(s)
    return out


EMPTY = {"int": ("num", 0), "count": ("num", 0), "bool": ("bool", False)}


def declared(body, types):
    """The body with a first value for each variable that gets one only inside an `if` and is read after it.
    Which value makes no difference: the reader refuses a function that may read a variable before it is set."""
    first = []
    for i, s in enumerate(body):
        if s[0] == "if":
            before = {t[1] for t in body[:i] if t[0] == "set"} | {t[1] for t in first}
            after = {e[1] for t in walk(body[i + 1:]) for p in parts(t) for e in subexpressions(p) if e[0] == "var"}
            first += [("set", x, EMPTY[types[x]]) for x in dict.fromkeys(assigned([s])) if x not in before and x in after and types[x] in EMPTY]
    return first + body


class Shape:
    """A function as: early returns and first values, one loop over a list or none, and what follows."""

    def __init__(self, function):
        self.f, self.types, self.params = function, dict(function.types), dict(function.params)
        body = declared(straight(self.settle(function.body)), self.types)
        if any(s[0] == "set" and {self.types[s[1]], self.number(s[2])} == {"int", "count"} for s in walk(body)):
            raise Unsupported("the proof doesn't mix lengths or counts with other ints")
        loops = [s for s in walk(body) if s[0] in ("each", "range", "while")]
        if len(loops) > 1:
            raise Unsupported("the proof covers one loop, not several")
        if any(s[0] == "break" for s in walk(body)):
            raise Unsupported("the proof doesn't cover `break`")
        self.loop, self.index = None, None
        if not loops:
            self.pre, self.post = without_continue(body), []
            return
        if loops[0] not in body:
            raise Unsupported("the proof doesn't cover a loop inside an `if`")
        at = body.index(loops[0])
        self.pre, self.loop, self.post = body[:at], loops[0], without_continue(body[at + 1:])
        if self.loop[0] == "range":
            _, i, xs, inner = self.loop
            if i in assigned(body):
                raise Unsupported(f"{i} is used for more than the loop")
            self.pre = self.pre + [("set", i, ("num", 0))]
            step = [("set", i, ("add", ("var", i), ("num", 1)))]
            self.loop = ("while", ("cmp", "<", ("var", i), ("len", xs)), self.appended(without_continue(inner), step))
        if self.loop[0] == "while":
            self.index, self.xs, inner = self.counted(self.loop)
            self.body = inner
        else:
            _, self.item, self.xs, inner = self.loop
            self.body = without_continue(inner)
            if self.item in assigned(body) or any(e == ("var", self.item) for s in walk(self.pre + self.post) for p in parts(s)
                                                  for e in subexpressions(p)):
                raise Unsupported(f"{self.item} is used for more than the loop")
            self.loop = ("each", self.item, self.xs, self.body)
        abstract = self.abstract(self.body)
        changed = set(assigned(self.body))
        need = live(self.post, ())
        while True:
            more = need | live(abstract, need)
            if more == need:
                break
            need = more
        self.state = [x for x in self.types if x in changed and x in need]

    def number(self, e):
        """"int", or "count" for a length, which Rust has another type for; None for what can be either, or isn't a number."""
        if e[0] == "var":
            return self.types.get(e[1])
        if e[0] in ("add", "sub"):
            return self.number(e[1]) or self.number(e[2])
        return {"len": "count", "at": "int"}.get(e[0])

    def appended(self, body, step):
        """The loop's body with `step` at the end, on every way that gets there."""
        return body if always_leaves(body) else body + step

    def settle(self, body):
        """Without the names for a value that never changes: n = len(xs), or a number."""
        while True:
            for at, s in enumerate(body):
                if (s[0] == "set" and assigned(body).count(s[1]) == 1 and s[1] not in {t[1] for t in walk(body) if t[0] in ("each", "range")}
                        and (s[2][0] in ("num", "len", "bool") or (s[2][0] == "var" and s[2][1] in self.params))):
                    body = replace(body[:at] + body[at + 1:], lambda e, x=s[1], v=s[2]: v if e == ("var", x) else e)
                    break
            else:
                return body

    def counted(self, loop):
        test, inner = loop[1], loop[2]
        if test[0] == "cmp" and test[2][0] == "len":
            test = ("cmp", MIRROR[test[1]], test[3], test[2])
        if not (test[0] == "cmp" and test[1] == "<" and test[2][0] == "var" and test[3][0] == "len" and test[3][1] in self.params):
            raise Unsupported("the proof covers `while i < len(xs)` only")
        i, xs = test[2][1], test[3][1]
        steps = (("set", i, ("add", ("var", i), ("num", 1))), ("set", i, ("add", ("num", 1), ("var", i))))
        if any(s[0] == "continue" for s in walk(inner)) or not inner or inner[-1] not in steps or assigned(inner).count(i) != 1:
            raise Unsupported(f"the proof wants {i} += 1 once, at the end of the loop")
        starts = [s for s in self.pre if s[0] == "set" and s[1] == i]
        if not starts or starts[-1][2] != ("num", 0) or self.types[i] != "count":
            raise Unsupported(f"the proof wants {i} to count from 0")
        return i, xs, inner

    def abstract(self, body):
        """The loop's body in terms of the item, not of the index."""
        if self.index is None:
            return body
        out = replace(body, lambda e: ("var", "@item") if e == ("at", self.xs, ("var", self.index)) else e)
        before = [s for s in out if not (s[0] == "set" and s[1] == self.index)]
        used = any(e == ("var", self.index) for s in walk(before) for p in parts(s) for e in subexpressions(p))
        return out if used else before


class Spec:
    """AnTT text for a shape's meaning.  Parameters are p_x, the loop's variables s_x, the item x."""

    def __init__(self, shape):
        self.shape = shape
        params = shape.f.params
        self.args = " ".join("p_" + p for p, _ in params)
        self.result = ANTT[shape.f.result]
        env = {}
        if shape.loop is None:
            self.answer = self.run(shape.pre, env, None)
            self.go = None
            return
        first = {}

        def start(env):
            if first and first != env:
                raise Unsupported("the proof doesn't cover first values that depend on an `if`")
            first.update(env)
            for x in shape.state:
                if x not in env:
                    raise Unsupported(f"{x} has no value before the loop")
            return self.call(self.args, "p_" + shape.xs, [env[x] for x in shape.state])
        self.answer = self.run(shape.pre, env, start)
        self.first = first
        fixed = {x: v for x, v in first.items() if x not in shape.state}
        names = {**fixed, **{x: "s_" + x for x in shape.state}}
        self.nil = self.run(shape.post, names, None)
        item = shape.item if shape.index is None else "@item"
        self.cons = self.run(shape.abstract(shape.body), {**names, item: "x"},
                             lambda env: self.call(self.args, "rest", [env[x] for x in shape.state]))
        self.go = True

    @staticmethod
    def call(args, items, state):
        return "(go " + " ".join([args, items, *state]) + ")"

    def run(self, body, env, end):
        if not body:
            if end is None:
                raise Unsupported("a way through the function without a result")
            return end(env)
        s, more = body[0], body[1:]
        if s[0] == "return":
            t = self.shape.f.result
            if s[1] == ("none",):
                return "None"
            text = self.expr(s[1], env, "int" if t == "opt" else t)
            return f"(Some {text})" if t == "opt" else text
        if s[0] == "set":
            return self.run(more, {**env, s[1]: self.expr(s[2], env, self.shape.types[s[1]])}, end)
        if s[0] == "append":
            return self.run(more, {**env, s[1]: f"({self.expr(('var', s[1]), env, 'list')} ++ ({self.expr(s[2], env, 'int')} ∷ []))"}, end)
        test = self.expr(s[1], env, "bool")
        return f"(cond {test} {self.run(s[2] + more, env, end)} {self.run(s[3] + more, env, end)})"

    def type(self, e):
        if e[0] == "num":
            return None
        if e[0] == "var":
            return "int" if e[1] == "@item" else self.shape.types[e[1]]
        if e[0] in ("add", "sub"):
            return "int" if "int" in (self.type(e[1]), self.type(e[2])) or e[0] == "sub" else "count"
        return {"len": "count", "at": "int"}.get(e[0], "bool")

    def expr(self, e, env, wanted):
        kind = e[0]
        if kind == "num":
            if wanted == "count":
                if e[1] < 0:
                    raise Unsupported("the proof doesn't mix lengths or counts with other ints")
                return str(e[1])
            return f"(pos {e[1]})" if e[1] >= 0 else f"(negsuc {-e[1] - 1})"
        if kind == "bool":
            return str(e[1]).lower()
        if kind == "empty":
            return "[]"
        if self.type(e) != wanted:
            raise Unsupported("the proof doesn't mix lengths or counts with other ints")
        if kind == "var":
            if e[1] in self.shape.params:
                return "p_" + e[1]
            if e[1] not in env:
                raise Unsupported(f"{e[1]} has no value before the loop")
            return env[e[1]]
        if kind == "len":
            if e[1] in self.shape.params:
                return f"(length p_{e[1]})"
            return f"(length {self.expr(('var', e[1]), env, 'list')})"
        if kind == "add":
            if wanted == "int":
                raise Unsupported("the proof doesn't cover arithmetic on ints, which could overflow")
            return f"({self.expr(e[1], env, 'count')} + {self.expr(e[2], env, 'count')})"
        if kind == "not":
            return f"(not {self.expr(e[1], env, 'bool')})"
        if kind in ("and", "or"):
            return f"({self.expr(e[1], env, 'bool')} {'&&' if kind == 'and' else '||'} {self.expr(e[2], env, 'bool')})"
        if kind == "cmp":
            t = self.type(e[2]) or self.type(e[3]) or "int"
            a, b = self.expr(e[2], env, t), self.expr(e[3], env, t)
            less, same = ("ltb_ℤ", "eqb_ℤ") if t == "int" else ("ltb", "eqb")
            return {"<": f"({less} {a} {b})", ">": f"({less} {b} {a})", "<=": f"(not ({less} {b} {a}))", ">=": f"(not ({less} {a} {b}))",
                    "==": f"({same} {a} {b})", "!=": f"(not ({same} {a} {b}))"}[e[1]]
        raise Unsupported("the proof doesn't cover " + {"sub": "arithmetic on ints, which could overflow", "at": "reading a list at another index"}.get(kind, kind))


def rust(shape, name, contract):
    """The function in Rust, which with its contract is Rattle."""
    types, params = shape.types, shape.params

    def expr(e):
        kind = e[0]
        if kind == "num":
            if not -2 ** 63 <= e[1] < 2 ** 63:
                raise Unsupported("a number that doesn't fit in an i64")
            return f"({e[1]})" if e[1] < 0 else str(e[1])
        if kind == "bool":
            return str(e[1]).lower()
        if kind == "empty":
            return "Vec::new()"
        if kind == "var":
            used(e[1])
            return "v_" + e[1]
        if kind == "len":
            used(e[1])
            return f"v_{e[1]}.len()"
        if kind == "at":
            return f"v_{e[1]}[{expr(e[2])}]"
        if kind == "not":
            return f"!({expr(e[1])})"
        sign = {"and": "&&", "or": "||", "add": "+", "sub": "-"}.get(kind) or e[1]
        return f"({expr(e[-2])} {sign} {expr(e[-1])})"

    def used(x):
        if x not in params and not any(x in s for s in scopes):
            raise Unsupported(f"the proof doesn't cover {x}, which gets its first value inside an `if` or a loop")

    def result(e):
        return "None" if e == ("none",) else f"Some({expr(e)})" if shape.f.result == "opt" else expr(e)

    def block(body, pad, last=False):
        scopes.append(set())
        for i, s in enumerate(body):
            end = last and i == len(body) - 1
            if s[0] == "return":
                lines.append(pad + (result(s[1]) if end else f"return {result(s[1])};"))
            elif s[0] == "set":
                value = expr(s[2])
                if any(s[1] in scope for scope in scopes):
                    lines.append(f"{pad}v_{s[1]} = {value};")
                else:
                    scopes[-1].add(s[1])
                    lines.append(f"{pad}let mut v_{s[1]}: {RUST[types[s[1]]]} = {value};")
            elif s[0] == "append":
                used(s[1])
                lines.append(f"{pad}v_{s[1]}.push({expr(s[2])});")
            elif s[0] == "if":
                lines.append(f"{pad}if {expr(s[1])} {{")
                block(s[2], pad + "    ", end)
                if s[3]:
                    lines.append(f"{pad}}} else {{")
                    block(s[3], pad + "    ", end)
                lines.append(pad + "}")
            else:
                head = f"while {expr(s[1])}" if s[0] == "while" else f"for &v_{s[1]} in v_{s[2]}"
                lines.append(f"{pad}'scan: {head} {{")
                scopes.append({s[1]} if s[0] == "each" else set())
                block(s[-1], pad + "    ")
                scopes.pop()
                lines.append(pad + "}")
        scopes.pop()

    given = ", ".join(f"v_{p}: {'&[i64]' if t == 'list' else RUST[t]}" for p, t in shape.f.params)
    lines = ["#[total]"] if contract else []
    lines.append(f"pub fn {name}({given}) -> {RUST[shape.f.result]}")
    if contract:
        lines.append("    ensures { result ≡ specs.answer " + " ".join(f"v_{p}" + (".now" if t == "list" else "") for p, t in shape.f.params) + " }")
    lines.append("{")
    scopes = [set()]
    whole = shape.pre + ([shape.loop] if shape.loop else []) + shape.post
    while whole and any(always_leaves([s]) for s in whole[:-1]):
        whole = whole[:-1]
    block(whole, "    ", True)
    return "\n".join([*lines, "}"]) + "\n"


def matched(old, new):
    """{variable of the old loop: the new version's variable with its value}: by name, or the only one of its type."""
    out, left = {}, [x for x in new.state if x != new.index]
    if old.index in old.state and new.index in new.state:
        out[old.index] = new.index
    for x in old.state:
        if x in left and old.types[x] == new.types[x]:
            out[x] = x
            left.remove(x)
    for x in old.state:
        same = [y for y in left if new.types[y] == old.types[x]]
        if x not in out and x != old.index and len(same) == 1 and sum(old.types[y] == old.types[x] and y not in out for y in old.state) == 1:
            out[x] = same[0]
            left.remove(same[0])
    if left:
        raise Unsupported(f"the proof has no rule for {left[0]}, which only one version keeps in its loop")
    return out


def invariant(shape, spec, pairs):
    """The loop's invariant for one version, in terms of the old version's spec."""
    now = {p: f"now.v_{p}.now" if t == "list" else f"now.args.v_{p}" for p, t in shape.f.params}
    args = " ".join(now[p] for p, _ in shape.f.params)
    whole = now[shape.xs]
    rest = f"(drop now.v_{shape.index} {whole})" if shape.index else "now.scan-iterator"

    def first(text):
        return re.sub(r"\bp_(\w+)", lambda m: now[m.group(1)], text)
    starts = [first(spec.first[x]) for x in spec.shape.state]
    values = [f"now.v_{pairs[x]}" if x in pairs else s for x, s in zip(spec.shape.state, starts)]
    out = [f"({spec.call(args, rest, values)} ≡ {spec.call(args, whole, starts)})"]
    if shape.index:
        out.append(f"(now.v_{shape.index} ≤ length {whole})")
    for x in dict.fromkeys(assigned(shape.body)):
        if shape.types[x] != "count" or x == shape.index:
            continue
        before = [s[2] for s in shape.pre if s[0] == "set" and s[1] == x]
        steps = [s[2] for s in walk(shape.body) if s[0] == "set" and s[1] == x]
        grows = [e[2][1] if e[2][0] == "num" else e[1][1] for e in steps if e[0] == "add" and ("var", x) in e and "num" in (e[1][0], e[2][0])]
        if len(grows) != sum(e[0] != "num" for e in steps) or not before or before[-1][0] != "num":
            continue
        start = max([before[-1][1], *(e[1] for e in steps if e[0] == "num")])
        by = "" if sum(grows) == 1 else f"{sum(grows)} * "
        out.append(f"(now.v_{x} ≤ {start} + {by}now.v_{shape.index})" if shape.index else
                   f"(now.v_{x} + {by}length {rest} ≤ {start} + {by}length {whole})")
    return " × ".join(out)


def crate(old, new, name):
    """{file: text} of the crate, and the plain Rust of both versions."""
    a, b = Shape(old), Shape(new)
    if old.result != new.result or [t for _, t in old.params] != [t for _, t in new.params]:
        raise Unsupported("the two versions have different types")
    spec = Spec(a)
    if bool(a.loop) != bool(b.loop):
        raise Unsupported("the proof has no rule for a loop that only one version has")
    if a.loop and a.xs != b.xs:
        raise Unsupported("the two versions go through different lists")
    kinds = [ANTT[t] for _, t in old.params]
    specs, lemmas, rules = [NAMES], [], ["auto", "append-nil", "append_assoc", "drop_next", "drop_of_length-le"]
    if a.loop:
        state = [ANTT[a.types[x]] for x in a.state]
        names = " ".join("s_" + x for x in a.state)
        specs += [f"abbrev pub go : {' → '.join([*kinds, 'List ℤ', *state, spec.result])}",
                  f"go {spec.args} [] {names} = {spec.nil}", f"go {spec.args} (x ∷ rest) {names} = {spec.cons}", ""]
        bound = " ".join([*(f"(p_{p} : {ANTT[t]})" for p, t in old.params), *(f"(s_{x} : {t})" for x, t in zip(a.state, state))])
        lemmas += [f"pub go-nil : {bound} → go {spec.args} [] {names} ≡ {spec.nil}", f"go-nil {spec.args} {names} = refl", "",
                   f"pub go-cons : {bound} (x : ℤ) (rest : List ℤ) → go {spec.args} (x ∷ rest) {names} ≡ {spec.cons}",
                   f"go-cons {spec.args} {names} x rest = refl", ""]
        rules += ["go-nil", "go-cons"]
        for x in a.state:   # a flag that, once set, stays set: a version that returns there and then is the same
            values = [s[2] for s in walk(a.body) if s[0] == "set" and s[1] == x]
            if a.types[x] == "bool" and a.state == [x] and a.post == [("return", ("var", x))] and values and all(v == values[0] and v[0] == "bool" for v in values):
                v = str(values[0][1]).lower()
                params = " ".join(f"(p_{p} : {ANTT[t]})" for p, t in old.params)
                lemmas += [f"pub stays : {params} (rest : List ℤ) → go {spec.args} rest {v} ≡ {v}", f"stays {spec.args} [] = refl",
                           f"stays {spec.args} (x ∷ rest) = grind (auto, go-cons, stays {spec.args} rest)", ""]
                rules.append("stays")
    specs += [f"abbrev pub answer : {' → '.join([*kinds, spec.result])}", f"answer {spec.args} = {spec.answer}", ""]
    proofs = ["from RattleGenerated.Prelude use ThisTarget", "mod proofs ⦃this_target : ThisTarget⦄ where", "", NAMES
              + "from Rattle.core.specs.Lemmas.Auto use auto\nfrom Rattle.core.specs.Lemmas.Unsafe.Elements use drop_next",
              "from native.List use drop_of_length-le", "from std.List use append-nil, append_assoc", "from std.Path use refl, ◌≡◌"]
    proofs += [f"from Rattle.{name}.specs use go"] * bool(a.loop) + ["", *lemmas, f"pub ruleset default_tactic = ({', '.join(rules)})", ""]
    files = {("src", "lib.rt"): '#![targets("x86_64-linux")]\n\n' + rust(a, "before", True) + "\n" + rust(b, "after", True),
             ("specs", "Lib.antt"): "\n".join(specs), ("proofs", "Lib.antt"): "\n".join(proofs),
             ("BUILD.bazel",): f'load("@rattle//bazel:rules.bzl", "rattle_library")\n\nrattle_library(name = "{name}", deps = ["@rattle//library/std"])\n'}
    if a.loop:
        records = []
        for which, shape in (("before", a), ("after", b)):
            measure = [f"  scan-measure = λ now. length now.v_{shape.xs} - now.v_{shape.index};"] if shape.index else []
            pairs = {x: x for x in a.state} if which == "before" else matched(a, b)
            records += [f"abbrev pub {which} {{𝓁}} : {which}-given {{𝓁, _}}", f"{which} = record {{",
                        f"  scan = λ now. {invariant(shape, spec, pairs)};", *measure, "}", ""]
        files["proofs", "Invariants.antt"] = "\n".join(
            ["from RattleGenerated.Prelude use ThisTarget", "mod invariants ⦃this_target : ThisTarget⦄ where", "", NAMES
             + "from Prim.Native.Nat use ◌-◌", "from std.Path use ◌≡◌", f"from Rattle.{name}.crate.given use before-given, after-given",
             f"from Rattle.{name}.specs use go", "", *records])
    return files, rust(a, "before", False) + "\n" + rust(b, "after", False)


def together(pairs, name):
    """One crate for many pairs of versions without loops, each with its own two contracts: Rattle takes longer to start than to
    prove one."""
    code, specs = ['#![targets("x86_64-linux")]\n'], [NAMES]
    for i, (old, new) in enumerate(pairs):
        a, b = Shape(old), Shape(new)
        if a.loop or b.loop:
            raise ValueError("a loop needs a crate of its own")
        spec = Spec(a)
        for shape, which in ((a, "before"), (b, "after")):
            text = rust(shape, f"{which}_{i}", True)
            if text.count("specs.answer ") != 1:
                raise RuntimeError("a function without its contract")
            code.append(text.replace("specs.answer ", f"specs.answer_{i} "))
        specs += [f"abbrev pub answer_{i} : {' → '.join([*(ANTT[t] for _, t in old.params), spec.result])}", f"answer_{i} {spec.args} = {spec.answer}", ""]
    files, _ = crate(*pairs[0], name)
    return {**files, ("src", "lib.rt"): "\n".join(code), ("specs", "Lib.antt"): "\n".join(specs)}


def run_rust(code, function, results, rustc="rustc"):
    """Whether rustc's build of the plain Rust gives the results that TLC found.  None, or the first difference."""
    cases, expected = [], []

    def literal(v, t):
        if t == "list":
            return "&[" + ", ".join(map(str, v)) + "]"
        return str(v).lower()
    for args, old, new in results:
        if old[0] in ("value", "none"):
            cases.append("(" + "".join(literal(v, t) + ", " for v, (_, t) in zip(args, function.params)) + ")")
            expected.append((args, None if old[0] == "none" else old[1]))
    types = "".join(("&[i64]" if t == "list" else RUST[t]) + ", " for _, t in function.params)
    call = ", ".join(f"c.{i}" for i in range(len(function.params)))
    main = (f"\nstatic CASES: &[({types})] = &[{', '.join(cases)}];\n\nfn main() {{\n    for c in CASES {{\n"
            f"        println!(\"{{:?}}|{{:?}}\", before({call}), after({call}));\n    }}\n}}\n")
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "main.rs"), "w", encoding="utf-8") as handle:
            handle.write(code + main)
        built = subprocess.run([rustc, "--edition", "2021", "-C", "overflow-checks=on", "-A", "warnings", "main.rs", "-o", "main"],
                               cwd=folder, capture_output=True, text=True)
        if built.returncode:
            raise Mistranslated(f"rustc refuses the translation:\n{built.stderr[:1500]}")
        ran = subprocess.run([os.path.join(folder, "main")], capture_output=True, text=True, timeout=60)
    lines = ran.stdout.splitlines()
    if ran.returncode or len(lines) != len(expected):
        return f"the Rust stopped after {len(lines)} of {len(expected)} inputs: {ran.stderr[:200]}"
    for line, (args, wanted) in zip(lines, expected):
        text = str(wanted).lower() if isinstance(wanted, bool) else str(wanted)
        text = f"Some({text})" if function.result == "opt" and wanted is not None else text
        if line != f"{text}|{text}":
            return f"on {args} the Rust gives {line}, not {text}"
    return None


MODULE = 'bazel_dep(name = "rattle")\nlocal_path_override(module_name = "rattle", path = %s)\n'


class Prover:
    """Rattle's own build, in a Bazel workspace that is kept: the first build there also proves Rattle's library."""

    def __init__(self, folder, bazel, workspace, root=None):
        self.command = [bazel, *([f"--output_user_root={root}"] if root else [])]
        self.workspace = os.path.abspath(workspace)
        os.makedirs(self.workspace, exist_ok=True)
        self.module = MODULE % json.dumps(os.path.abspath(folder), ensure_ascii=False)
        with self.alone():   # several first runs at once
            pass

    @contextlib.contextmanager
    def alone(self):
        """One run at a time in a workspace, from writing a crate to the verdict on it."""
        with open(os.path.join(self.workspace, ".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.settle()
            yield

    def settle(self):
        """The workspace is for this Rattle: another run may have had another one, or a wrong path."""
        path, text = os.path.join(self.workspace, "MODULE.bazel"), ""
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        if text and not re.fullmatch(re.escape(MODULE).replace("%s", '".*"'), text):
            raise RuntimeError(f"{path} is not from tq debt; give another workspace (--workspace or $TQ_RATTLE_WORKSPACE)")
        if text != self.module:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(self.module)

    def prove(self, files, name):
        """(whether Rattle accepts the crate, why not)"""
        with self.alone():
            return self.build(files, name)

    def prove_all(self, crates):
        """prove() for each of [(files, name)], with different names: in one build, so that Bazel uses all processors.  Only if
        that build fails does each crate get one of its own, to see which it was."""
        with self.alone():
            for files, name in crates:
                self.write(files, name)
            run = subprocess.run([*self.command, "build", "--noshow_progress", "--keep_going", *(f"//{name}:{name}" for _, name in crates)],
                                 cwd=self.workspace, capture_output=True, text=True, timeout=3600)
            if re.search("axiom", run.stdout + run.stderr, re.I):
                return [(False, "Rattle reports an axiom, in this crate or one built with it")] * len(crates)
            if run.returncode == 0:
                return [(True, "")] * len(crates)
            return [self.build(files, name) for files, name in crates]

    def write(self, files, name):
        folder = os.path.join(self.workspace, name)
        for parts_, text in files.items():
            path = os.path.join(folder, *parts_)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        invariants = os.path.join(folder, "proofs", "Invariants.antt")
        if ("proofs", "Invariants.antt") not in files and os.path.exists(invariants):
            os.remove(invariants)

    def build(self, files, name):
        self.write(files, name)
        done = os.path.join(self.workspace, ".built")
        if not os.path.exists(done):
            print(f"The first proof in {self.workspace} takes about 25 minutes and 9 GB, as Bazel also builds and proves Rattle's library.  Later ones take seconds.",
                  file=sys.stderr, flush=True)
        run = subprocess.run([*self.command, "build", "--noshow_progress", f"//{name}:{name}"], cwd=self.workspace, capture_output=True,
                             text=True, timeout=3600)
        out = run.stdout + run.stderr
        if run.returncode == 0:
            with open(done, "w", encoding="utf-8"):
                pass
            return (False, "Rattle reports an axiom") if re.search("axiom", out, re.I) else (True, "")
        goals = re.findall(r"^    goal ([\w-]+), line \d+", out, re.M)
        errors = re.findall(r"^error: (.*)$", out, re.M)
        if not goals and not errors:
            raise RuntimeError(f"Rattle's build failed, but not on a proof:\n{out[-1500:]}")
        with open(done, "w", encoding="utf-8"):
            pass
        return False, "open goals: " + ", ".join(dict.fromkeys(goals)) if goals else errors[0][:300]
