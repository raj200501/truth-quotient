"""Compile a small subset of Rattle to TLA+, contracts included.

Each `pub fn` becomes a module: one variable per local, a program counter, one action per statement, and

  NoFault      no operator, index or callee's `requires` is used where Rattle leaves it undefined
  Ensures      every `ensures` clause, when the function returns
  Terminates   for a `#[total]` function

`requires` restricts the initial states.  The definitions of specs/Lib.antt that the clauses name are compiled
too, so no contract is transcribed by hand.  Calls to functions of the same file are inlined (recursion is refused).
Anything outside the subset raises Unsupported: nothing is skipped silently.

Given proofs/Invariants.antt, a second module per function, NAME_inductive, checks the loops the way a Rattle proof has
to: it also starts at the head of every loop from every state the loop's invariant allows (a loop keeps only what its
invariant says), and a call is replaced by the callee's contract (a caller never sees a body).  It adds

  Invariant_x  loop x's invariant holds whenever its head is reached: on entry, and after a pass from any state it allows
  Measure_x    loop x's measure is smaller at the end of every pass than at its start

Subset: `&[u64]`, `Vec<u64>`, `u64`, `usize`, `bool`; let, assignment, `+=`, `-=`, while, `for &x in`, if/else, return,
indexing, len, Vec::new, push, sort_unstable; + - comparisons ! && ||.  A file may instead be about posts, by
`pub type Post = (i64, u64);`: then lists hold those, .0 and .1 read them, and `sort_unstable_by` takes a closure whose
body is one value.  A call inside a larger expression has to be of a function whose body is one value.

Usage: python rattle2tla.py SRC.rt SPECS.antt INVARIANTS.antt OUT_DIR
"""
import os
import re
import sys


class Unsupported(Exception):
    pass


# -- tokens ------------------------------------------------------------------------------------------------------------

TOKEN = re.compile(r"//[^\n]*|\s+|(?P<num>\d+)\b|(?P<name>[A-Za-z_][A-Za-z_0-9]*)"
                   r"|(?P<op>->|::|\+=|-=|==|!=|<=|>=|&&|\|\||[-+<>=!&|(){}\[\],;:.#])")


class Tokens:
    def __init__(self, text, line=1):
        self.items, at = [], 0
        while at < len(text):
            match = TOKEN.match(text, at)
            if match is None:
                raise Unsupported(f"line {line}: {text[at]!r}")
            if match.lastgroup:
                self.items.append((match.lastgroup, match.group(), line))
            line += match.group().count("\n")
            at = match.end()
        self.at = 0
        self.posts = False    # whether the file has declared `Post`
        self.closures = []    # in the function being read

    def peek(self, ahead=0):
        return self.items[self.at + ahead][1] if self.at + ahead < len(self.items) else None

    @property
    def line(self):
        return self.items[min(self.at, len(self.items) - 1)][2]

    def next(self):
        if self.at >= len(self.items):
            raise Unsupported("unexpected end of the file")
        self.at += 1
        return self.items[self.at - 1]

    def take(self, *texts):
        """Consume these tokens if they come next."""
        if all(self.peek(i) == t for i, t in enumerate(texts)):
            self.at += len(texts)
            return True
        return False

    def need(self, *texts):
        for text in texts:
            if self.peek() != text:
                raise Unsupported(f"line {self.line}: expected {text!r}, found {self.peek()!r}")
            self.at += 1

    def name(self):
        kind, text, line = self.next()
        if kind != "name":
            raise Unsupported(f"line {line}: expected a name, found {text!r}")
        return text


# -- Rattle: parser ----------------------------------------------------------------------------------------------------
# Expressions: (kind, line, ...).  Clauses are cut out of the text first, since they are AnTT.

# Types: int (u64 or usize), bool, list (of u64), and, in a file that declares `Post`: post, score (its .0), posts.  A
# reference has its target's type, since nothing in the subset changes what one points to.
TYPES = {"u64": "int", "usize": "int", "bool": "bool"}
ITEM = {"list": "int", "posts": "post"}
SEEN = ("list", "posts", "post")   # what a clause sees as `x.now`, since the subset only takes these by reference
KEYWORDS = {"let", "mut", "while", "for", "in", "if", "else", "return", "fn", "pub", "loop", "match", "break", "continue",
            "unsafe", "as", "struct", "enum", "impl", "trait", "mod", "use", "static", "const", "ref", "move", "where"}


def cut_clauses(source):
    """(the source with every clause blanked out, [(kind, text, position)])."""
    code = re.sub(r"//[^\n]*", lambda m: " " * len(m.group()), source)
    clauses, out = [], list(code)
    for match in re.finditer(r"\b(requires|ensures|ghost)\b([^{};]*)\{", code):
        name = match.group(2).strip()
        if name and not (match.group(1) == "ensures" and re.fullmatch(r"[a-z]\w*", name) and name != "io"):
            raise Unsupported(f"named or unusual clause: {match.group().strip()}")
        depth, end = 1, match.end()
        while depth:
            if end >= len(code):
                raise Unsupported("unclosed clause")
            depth += {"{": 1, "}": -1}.get(code[end], 0)
            end += 1
        body_end = end - 1
        if match.group(1) == "ghost":   # a ghost item ends with a semicolon
            end = re.compile(r"\s*;?").match(code, end).end()
        clauses.append((match.group(1), code[match.end():body_end].strip(), match.start()))
        out[match.start():end] = [c if c == "\n" else " " for c in code[match.start():end]]
    return "".join(out), clauses


def parse_type(t):
    if t.take("&", "[", "u64", "]") or t.take("Vec", "<", "u64", ">"):
        return "list"
    if t.posts and (t.take("&", "[", "Post", "]") or t.take("Vec", "<", "Post", ">")):
        return "posts"
    if t.posts and t.take("&", "Post"):
        return "post"
    name = t.name()
    if name not in TYPES:
        raise Unsupported(f"line {t.line}: type {name}")
    return TYPES[name]


def parse_file(source):
    code, clauses = cut_clauses(source)
    if not re.search(r'#!\[targets\("x86_64-linux"\)\]', code):
        raise Unsupported('the crate must say #![targets("x86_64-linux")]: usize is modelled as 64 bits')
    code = re.sub(r"#!\[targets\([^\n]*\)\]", lambda m: " " * len(m.group()), code)
    starts = [m.start() for m in re.finditer(r"\bfn\b", code)]
    t, functions = Tokens(code), {}
    while t.peek() is not None:
        if not functions and t.take("use", "std", "::", "cmp", "::", "Ordering", ";"):
            continue
        if not functions and t.take("pub", "type", "Post", "=", "(", "i64", ",", "u64", ")", ";"):
            t.posts = True
            continue
        t.closures = []
        total = t.take("#", "[", "total", "]")
        t.need("pub", "fn")
        line, name = t.line, t.name()
        t.need("(")
        params = []
        while not t.take(")"):
            param = t.name()
            t.need(":")
            params.append((param, parse_type(t)))
            if t.peek() != ")":
                t.need(",")
        t.need("->")
        result = parse_type(t)
        body = parse_block(t)
        here = starts[len(functions)]
        after = starts[len(functions) + 1] if len(functions) + 1 < len(starts) else len(code)
        inside = code.index("{", here)
        mine = [(kind, text) for kind, text, at in clauses if here < at < inside]
        within = [(kind, text) for kind, text, at in clauses if inside < at < after]
        if [kind for kind, _ in within] != ["ensures"] * len(t.closures) or len(within) > 1:
            raise Unsupported(f"line {line}: {name}: clauses in a body, other than one closure's one ensures")
        if name in functions or any(kind == "ghost" for kind, _ in mine):
            raise Unsupported(f"line {line}: {name}: a second definition or a ghost block between functions")
        functions[name] = {"name": name, "line": line, "total": total, "params": params, "result": result, "body": body,
                           "within": [text for _, text in within],
                           "requires": [text for kind, text in mine if kind == "requires"],
                           "ensures": [text for kind, text in mine if kind == "ensures"]}
    return functions


def parse_block(t):
    """A list of statements; the last may be ("tail", line, expression)."""
    t.need("{")
    out = []
    while not t.take("}"):
        if out and out[-1][0] == "tail":
            raise Unsupported(f"line {t.line}: a statement after the block's value")
        line = t.line
        if t.take("let"):
            t.take("mut")
            name = t.name()
            t.need("=")
            out.append(("let", line, name, parse_expr(t)))
            t.need(";")
        elif t.take("while"):
            out.append(("while", line, parse_expr(t), parse_block(t)))
        elif t.take("for"):
            t.need("&")
            name = t.name()
            t.need("in")
            out.append(("for", line, name, parse_expr(t), parse_block(t)))
        elif t.peek() == "if":
            out.append(parse_if(t))
        elif t.take("return"):
            out.append(("return", line, parse_expr(t)))
            t.need(";")
        else:
            left = parse_expr(t)
            if t.take("="):
                out.append(("assign", line, left, parse_expr(t)))
                t.need(";")
            elif t.peek() in ("+=", "-="):
                op = t.next()[1][0]
                out.append(("assign", line, left, ("bin", line, op, left, parse_expr(t))))
                t.need(";")
            elif t.take(";"):
                out.append(("do", line, left))
            else:
                out.append(("tail", line, left))
    return out


def parse_if(t):
    line = t.line
    t.need("if")
    condition, then = parse_expr(t), parse_block(t)
    other = []
    if t.take("else"):
        other = [parse_if(t)] if t.peek() == "if" else parse_block(t)
    return ("if", line, condition, then, other)


AND, OR = "/\\", "\\/"
LEVELS = (("||",), ("&&",), ("==", "!=", "<", ">", "<=", ">="), ("+", "-"))


def parse_expr(t, level=0):
    if level == len(LEVELS):
        return parse_unary(t)
    left = parse_expr(t, level + 1)
    while t.peek() in LEVELS[level]:
        _, op, line = t.next()
        left = ("bin", line, op, left, parse_expr(t, level + 1))
        if level == 2 and t.peek() in LEVELS[2]:
            raise Unsupported(f"line {line}: chained comparison")
    return left


def parse_unary(t):
    line = t.line
    if t.take("!"):
        return ("not", line, parse_unary(t))
    if t.take("("):
        out = parse_expr(t)
        t.need(")")
    elif t.take("Ordering", "::"):
        name = t.name()
        if name not in ("Less", "Equal", "Greater"):
            raise Unsupported(f"line {line}: Ordering::{name}")
        return ("ordering", line, name)
    elif t.peek() == "if":
        _, _, condition, then, other = parse_if(t)
        if [s[0] for s in then] != ["tail"] or [s[0] for s in other] != ["tail"]:
            raise Unsupported(f"line {line}: an `if` used as a value needs one expression in each arm")
        return ("cond", line, condition, then[0][2], other[0][2])
    elif t.take("Vec", "::", "new", "(", ")"):
        return ("empty", line, "posts" if t.posts else "list")
    else:
        kind, text, line = t.next()
        if kind == "num":
            out = ("num", line, int(text))
        elif text in ("true", "false"):
            out = ("bool", line, text)
        elif kind != "name" or text in KEYWORDS:
            raise Unsupported(f"line {line}: {text!r}")
        elif t.take("("):
            out = ("call", line, text, parse_args(t))
        else:
            out = ("var", line, text)
    while t.peek() in ("[", "."):
        if t.take("["):
            out = ("index", line, out, parse_expr(t))
            t.need("]")
        else:
            t.need(".")
            if t.peek() in ("0", "1"):
                out = ("field", line, out, int(t.next()[1]))
                continue
            method = t.name()
            t.need("(")
            out = ("method", line, method, out, parse_args(t))
    return out


def parse_closure(t):
    """`|a: &Post, b: &Post| -> Ordering { .. }`, whose body has to be one value.  Its clause is cut out before."""
    line = t.line
    t.need("|")
    first = t.name()
    t.need(":", "&", "Post", ",")
    second = t.name()
    t.need(":", "&", "Post", "|", "->", "Ordering")
    out = ("closure", line, first, second, as_value(parse_block(t), line))
    t.closures.append(out)
    return out


def as_value(block, line):
    """The expression that a block without steps stands for."""
    if len(block) == 1 and block[0][0] == "tail":
        return block[0][2]
    if len(block) == 1 and block[0][0] == "if":
        _, at, condition, then, other = block[0]
        return ("cond", at, condition, as_value(then, at), as_value(other, at))
    raise Unsupported(f"line {line}: a body with steps, where one value is needed")


def parse_args(t):
    args = []
    while not t.take(")"):
        t.take("&")
        args.append(parse_closure(t) if t.peek() == "|" else parse_expr(t))
        if t.peek() != ")":
            t.need(",")
    return args


# -- AnTT: clauses and specs -------------------------------------------------------------------------------------------

ANTT = re.compile(r"\s+|(?P<num>\d+)(?![\w.])|(?P<name>[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*)*)|(?P<op>\+\+|<ℤ|&&|\|\||[-+():ℕ→↔×⊎≡≢≤≥<>λ.])")
RELATIONS = {"≡": "=", "≢": "#", "≤": "<=", "≥": ">=", "<": "<", ">": ">", "<ℤ": "<"}
KNOWN = {"take": ("Take", 2), "drop": ("Drop", 2), "length": ("Len", 1), "min": ("Min", 2), "Mem": ("Mem", 2), "Perm": ("Perm", 2),
         "ltb": ("Less", 2), "eqb": ("Same", 2), "ltb_ℤ": ("Less", 2), "eqb_ℤ": ("Same", 2), "by_tests": ("ByTests", 2)}
BOUND = {"ℕ": "Nats", "List ℕ": "Lists", "Post": "Posts", "List Post": "PostLists"}


class Clause:
    """A proposition of the clauses' subset of AnTT, as TLA+.  `names` maps what is in scope to TLA+ text and `specs`
    the spec functions to their number of arguments.  A bound number ranges over Nats and a bound list over Lists, both in
    `(x : T) → P` (for all) and in `(x : T) × P` (there is)."""

    def __init__(self, text, names, specs):
        self.text, self.items, at = text, [], 0
        while at < len(text):
            match = ANTT.match(text, at)
            if match is None:
                raise Unsupported(f"clause {text!r}: {text[at]!r}")
            if match.lastgroup:
                self.items.append(match.group())
            at = match.end()
        self.at, self.names, self.specs = 0, dict(names), specs

    def tla(self):
        out = self.arrow()
        if self.at != len(self.items):
            raise Unsupported(f"clause {self.text!r}: stopped at {self.items[self.at]!r}")
        return out

    def peek(self, ahead=0):
        return self.items[self.at + ahead] if self.at + ahead < len(self.items) else None

    def next(self):
        if self.at >= len(self.items):
            raise Unsupported(f"clause {self.text!r}: it stops short")
        self.at += 1
        return self.items[self.at - 1]

    def need(self, text):
        if self.next() != text:
            raise Unsupported(f"clause {self.text!r}: expected {text!r}")

    def arrow(self):
        if self.peek() == "(" and self.peek(2) == ":":
            self.need("(")
            name = self.next()
            self.need(":")
            kind = []
            while self.peek() != ")":
                kind.append(self.next())
            self.need(")")
            sign = self.next()
            if sign not in ("→", "×"):
                raise Unsupported(f"clause {self.text!r}: expected '→' or '×'")
            domain = BOUND.get(" ".join(kind).replace("specs.", ""))
            if domain is None:
                raise Unsupported(f"clause {self.text!r}: a bound {' '.join(kind)}")
            before, self.names[name] = self.names.get(name), f"{name}_"
            body = self.arrow()
            self.names.pop(name)
            if before is not None:
                self.names[name] = before
            return f"(\\{'A' if sign == '→' else 'E'} {name}_ \\in {domain} : {body})"
        left = self.both()
        if self.peek() == "→":
            self.next()
            return f"({left} => {self.arrow()})"
        if self.peek() == "↔":
            self.next()
            right = self.both()
            if self.peek() in ("→", "↔"):
                raise Unsupported(f"clause {self.text!r}: ↔ mixed with → needs parentheses")
            return f"({left} <=> {right})"
        return left

    def both(self):
        left = self.relation()
        if self.peek() in ("×", "⊎"):
            sign = self.peek()
            parts = [left]
            while self.peek() == sign:
                self.next()
                parts.append(self.relation())
            if self.peek() in ("×", "⊎"):
                raise Unsupported(f"clause {self.text!r}: × mixed with ⊎ needs parentheses")
            return "(" + (" /\\ " if sign == "×" else " \\/ ").join(parts) + ")"
        return left

    def tests(self):
        """A && B && .. or A || B || .., on values of type Bool."""
        left, sign = self.sum(), self.peek()
        if sign not in ("&&", "||"):
            return left
        parts = [left]
        while self.peek() == sign:
            self.next()
            parts.append(self.sum())
        if self.peek() in ("&&", "||", *RELATIONS):
            raise Unsupported(f"clause {self.text!r}: {sign} mixed with {self.peek()} needs parentheses")
        return "(" + (" /\\ " if sign == "&&" else " \\/ ").join(parts) + ")"

    def relation(self):
        left = self.tests()
        if self.peek() in RELATIONS:
            sign = RELATIONS[self.next()]
            left = f"({left} {sign} {self.sum()})"
            if self.peek() in RELATIONS:
                raise Unsupported(f"clause {self.text!r}: chained relation")
        return left

    def sum(self):
        left = self.apply()
        while self.peek() in ("+", "-", "++"):
            sign, right = self.next(), self.apply()
            left = f"Monus({left}, {right})" if sign == "-" else f"({left} {'+' if sign == '+' else chr(92) + 'o'} {right})"
        return left

    def conjuncts(self):
        """The parts of a top-level A × B × .., each as TLA+."""
        parts = [self.relation()]
        while self.peek() == "×":
            self.next()
            parts.append(self.relation())
        if self.at != len(self.items):   # not a plain product: one part
            self.at = 0
            return [self.tla()]
        return parts

    def apply(self):
        name = self.peek()
        if name == "Pairwise":
            self.next()
            order = self.peek()
            if order in self.specs and order not in self.names and self.specs[order] == 2:
                return f"Pairwise(Spec_{self.next()}, {self.atom()})"
            return f"Pairwise({self.function()}, {self.atom()})"
        plain = name[len("specs."):] if name and name.startswith("specs.") else name
        if name in KNOWN and name not in self.names:
            target, count = KNOWN[name]
        elif plain in self.specs and name not in self.names:
            target, count = f"Spec_{plain}", self.specs[plain]
        else:
            return self.atom()
        self.next()
        return f"{target}({', '.join(self.atom() for _ in range(count))})"

    def function(self):
        self.need("(")
        self.need("λ")
        names = []
        while self.peek() != ".":
            names.append(self.next())
        self.need(".")
        saved = dict(self.names)
        self.names.update({n: f"{n}_" for n in names})
        body = self.arrow()
        self.names = saved
        self.need(")")
        return f"LAMBDA {', '.join(n + '_' for n in names)} : {body}"

    def atom(self):
        out = self.plain_atom()
        while self.peek() == "." and self.peek(1) in ("0", "1"):   # a part of a pair
            self.next()
            out = f"{out}[{int(self.next()) + 1}]"
        return out

    def plain_atom(self):
        text = self.next()
        if text == "(":
            out = self.arrow()
            self.need(")")
            return out
        if text.isdigit():
            return text
        if text in ("true", "false"):
            return text.upper()
        if text in self.names:
            return self.names[text]
        raise Unsupported(f"clause {self.text!r}: {text!r} is not in scope")


def compile_specs(text):
    """({name: number of arguments}, TLA+ definitions) of the `abbrev pub` definitions of a spec file."""
    text = re.sub(r"--[^\n]*", "", text)
    counts, out = {}, []
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    for block in blocks:
        if all(line.startswith(("from ", "pub mod ")) for line in block.splitlines()):
            continue
        if block == "abbrev pub Post : Type 0\nPost = ℤ × ℕ":   # as RattlePrelude's Posts
            continue
        match = re.fullmatch(r"abbrev pub (\w+) :([^\n]*)→ (?:Type 0|Bool|Ordering)\n\1((?: \w+)*) =\s+(.*)", block, re.S)
        if match is None:
            raise Unsupported(f"spec definition: {block[:80]!r}")
        name, params = match.group(1), match.group(3).split()
        body = Clause(match.group(4), {p: f"{p}_" for p in params}, counts).tla()
        counts[name] = len(params)
        out.append(f"Spec_{name}({', '.join(p + '_' for p in params)}) == {body}")
    return counts, out


def parse_invariants(text):
    """{function: {field: the text after `λ now.`}} of a proofs/Invariants.antt."""
    text, out = re.sub(r"--[^\n]*", "", text), {}
    for match in re.finditer(r"^abbrev pub (\w+) [^\n]*\n\1 = record \{\n(.*?)^\}", text, re.S | re.M):
        fields = {}
        for field in filter(None, (f.strip() for f in match.group(2).split(";"))):
            parts = re.fullmatch(r"(loop-\w+(?:-measure)?) = λ now\.(?=\s)(.*)", field, re.S)
            if parts is None or parts.group(1) in fields:
                raise Unsupported(f"invariants of {match.group(1)}: {field[:60]!r}")
            fields[parts.group(1)] = " ".join(parts.group(2).split())
        out[match.group(1)] = fields
    if len(out) != len(re.findall(r"= record \{", text)):
        raise Unsupported("invariants: a record this does not read")
    return out


# -- code generation ---------------------------------------------------------------------------------------------------

DOMAINS = {"int": "Nats", "list": "Lists", "bool": "BOOLEAN", "post": "Posts", "posts": "PostLists"}
ORDERINGS = '{"Less", "Equal", "Greater"}'


def first_variable(e):
    """The first variable of a loop's condition, after which Rattle names the loop."""
    if e[0] == "var":
        return e[2]
    for part in e[2:]:
        for inner in part if isinstance(part, list) else [part]:
            found = first_variable(inner) if isinstance(inner, tuple) else None
            if found:
                return found
    return None


def seen(env):
    """{what a clause calls a parameter: its TLA+ text}"""
    return {p + (".now" if t in SEEN else ""): text for p, (text, t) in env.items()}


class Function:
    """One function as a state machine.  A node is one atomic step: it checks its obligations in order, then either
    updates variables and goes to one label, or branches."""

    def __init__(self, functions, root, specs, invariants=None):
        self.functions, self.root, self.specs = functions, functions[root], specs
        self.nodes, self.variables, self.loops = [], [], []
        self.modular = invariants is not None    # calls by contract, and loops from any state their invariant allows
        self.invariants = dict(invariants or {})

    def loop(self, name, env, line):
        """Record a loop; in a modular module, read its invariant and measure.  `env`: what is in scope at its head."""
        if not self.modular:
            return None
        if name in [known["name"] for known in self.loops]:
            raise Unsupported(f"line {line}: two loops named {name}")
        names = {f"now.{n}" + (".now" if n in dict(self.root["params"]) and t in SEEN else ""): v for n, (v, t) in env.items()}
        # `now.args` has the arguments, which nothing in the subset can change, so they are the parameters' variables.
        names.update({f"now.args.{n}" + (".now" if t in SEEN else ""): v for n, (v, t) in self.arguments.items()})
        if f"loop-{name}" not in self.invariants:
            raise Unsupported(f"line {line}: no invariant for loop-{name}")
        loop = {"name": name, "scope": list(env.values()), "head": None, "measure": None,
                "parts": Clause(self.invariants.pop(f"loop-{name}"), names, self.specs).conjuncts()}
        measure = self.invariants.pop(f"loop-{name}-measure", None)
        if measure is not None:   # a measure sees a `&` variable's value without the last .now
            plain = {**{f"now.{n}": v for n, (v, _) in env.items()}, **{f"now.args.{n}": v for n, (v, _) in self.arguments.items()}}
            loop["measure"] = Clause(measure, {**names, **plain}, self.specs).tla()
            loop["bound"] = self.variable(f"bound_{name}")
        self.loops.append(loop)
        return loop

    def variable(self, name):
        base, number = re.sub(r"_+$", "", name) or "v", 1
        unique = base
        while unique in self.variables or unique in ("pc", "fault"):
            number += 1
            unique = f"{base}_{number}"
        self.variables.append(unique)
        return unique

    def node(self, line, obligations, updates, target):
        """Add a step and return its label.  target: a label, or (condition, label if true, label if false)."""
        label = f"L{line}_{len(self.nodes) + 1}"
        self.nodes.append({"label": label, "line": line, "obligations": obligations, "updates": updates, "target": target})
        return label

    # expressions: (type, TLA+ text, [(condition that must hold, what is wrong otherwise)])
    def expr(self, e, env):
        kind, line = e[0], e[1]
        if kind == "num":
            return "int", str(e[2]), []
        if kind == "bool":
            return "bool", e[2].upper(), []
        if kind == "empty":
            return e[2], "<<>>", []
        if kind == "var":
            if e[2] not in env:
                raise Unsupported(f"line {line}: {e[2]} is not a local")
            name, type_ = env[e[2]]
            return type_, name, []
        if kind == "not":
            return "bool", f"~({self.typed(e[2], env, 'bool')[0]})", self.typed(e[2], env, "bool")[1]
        if kind == "index":
            type_, items, obligations = self.items(e[2], env)
            index, more = self.typed(e[3], env, "int")
            return ITEM[type_], f"{items}[{index} + 1]", obligations + more + [(f"{index} < Len({items})", f"index out of bounds, line {line}")]
        if kind == "field":
            pair, obligations = self.typed(e[2], env, "post")
            return ("score", "int")[e[3]], f"{pair}[{e[3] + 1}]", obligations
        if kind == "ordering":
            return "ordering", f'"{e[2]}"', []
        if kind == "call":
            return self.inline(e, env)
        if kind == "method":
            if e[2] != "len" or e[4]:
                raise Unsupported(f"line {line}: .{e[2]}() inside an expression")
            _, items, obligations = self.items(e[3], env)
            return "int", f"Len({items})", obligations
        if kind == "cond":
            test, obligations = self.typed(e[2], env, "bool")
            (t1, a, o1), (t2, b, o2) = self.expr(e[3], env), self.expr(e[4], env)
            if t1 != t2:
                raise Unsupported(f"line {line}: the arms have different types")
            return t1, f"(IF {test} THEN {a} ELSE {b})", (obligations + [(f"(({test}) => ({o}))", w) for o, w in o1]
                                                          + [(f"(~({test}) => ({o}))", w) for o, w in o2])
        if kind == "bin":
            op = e[2]
            if op in ("&&", "||"):   # the right side runs, and has to be defined, only when the left side lets it
                a, o1 = self.typed(e[3], env, "bool")
                b, o2 = self.typed(e[4], env, "bool")
                guard = f"({a})" if op == "&&" else f"~({a})"
                return "bool", f"({a} {AND if op == '&&' else OR} {b})", o1 + [
                    (f"({guard} => ({o}))", w) for o, w in o2]
            if op in ("==", "!="):
                (t1, a, o1), (t2, b, o2) = self.expr(e[3], env), self.expr(e[4], env)
                if t1 != t2 or t1 not in ("int", "score", "bool"):
                    raise Unsupported(f"line {line}: {op} on {t1} and {t2}")
                return "bool", f"({a} {'=' if op == '==' else '#'} {b})", o1 + o2
            if op not in ("+", "-") and self.expr(e[3], env)[0] == "score":   # an i64, only compared
                (a, o1), (b, o2) = self.typed(e[3], env, "score"), self.typed(e[4], env, "score")
                return "bool", f"({a} {op} {b})", o1 + o2
            a, o1 = self.typed(e[3], env, "int")
            b, o2 = self.typed(e[4], env, "int")
            if op == "+":
                return "int", f"({a} + {b})", o1 + o2 + [(f"{a} + {b} <= UMax", f"overflow, line {line}")]
            if op == "-":
                return "int", f"({a} - {b})", o1 + o2 + [(f"{a} >= {b}", f"subtraction below zero, line {line}")]
            return "bool", f"({a} {op} {b})", o1 + o2
        raise Unsupported(f"line {line}: {kind} inside an expression")

    def inline(self, e, env):
        """A call inside an expression, of a function whose body is one value and which has no `requires`."""
        callee = self.functions.get(e[2])
        if callee is None or len(callee["params"]) != len(e[3]) or e[2] == self.root["name"]:
            raise Unsupported(f"line {e[1]}: call of {e[2]}")
        if callee["requires"] or [s[0] for s in callee["body"]] != ["tail"]:
            raise Unsupported(f"line {e[1]}: call of {e[2]} inside an expression")
        inner, obligations = {}, []
        for (param, wanted), arg in zip(callee["params"], e[3]):
            text, more = self.typed(arg, env, wanted)
            inner[param] = (text, wanted)
            obligations += more
        if self.modular:   # known by its contract alone, which has to leave one result
            wanted, names = callee["result"], seen(inner)
            promised = f" {AND} ".join(Clause(text, {**names, "result": "r_"}, self.specs).tla() for text in callee["ensures"]) or "TRUE"
            return wanted, f"(CHOOSE r_ \\in {DOMAINS[wanted]} : {promised})", obligations + [
                (f"Cardinality({{r_ \\in {DOMAINS[wanted]} : {promised}}}) = 1", f"{e[2]}'s contract does not fix its result, line {e[1]}")]
        text, more = self.typed(callee["body"][0][2], inner, callee["result"])
        return callee["result"], text, obligations + more

    def sort_by(self, line, name, closure):
        """`sort_unstable_by`: its contract promises a permutation, sorted by the comparison if that is a total order.
        The comparison has a contract too: that its body meets it is checked before the step."""
        _, at, first, second, body = closure
        if first == second:
            raise Unsupported(f"line {at}: two parameters of one name")
        env = {first: ("a_", "post"), second: ("b_", "post")}
        text, more = self.typed(body, env, "ordering")
        promise = Clause(self.root["within"][0], {**seen(env), "result": text if not self.modular else "o_"}, self.specs).tla()
        pairs = "\\A a_, b_ \\in Posts : "
        checks = [(f"({pairs}({o}))", w) for o, w in more]
        wrong = f"the comparison breaks its ensures, line {at}"
        if self.modular:
            checks.append((f"({pairs}\\E o_ \\in {{{text}}} : {promise})", wrong))
            checks.append((f"({pairs}Cardinality({{o_ \\in {ORDERINGS} : {promise}}}) = 1)", f"the comparison's contract does not fix it, line {at}"))
            text = f"(CHOOSE o_ \\in {ORDERINGS} : {promise})"
        else:
            checks.append((f"({pairs}{promise})", wrong))
        return lambda after: self.node(line, checks, {name: ("\\in", f"PermsBy(LAMBDA a_, b_ : {text}, {name})")}, after)

    def items(self, e, env):
        type_, text, obligations = self.expr(e, env)
        if type_ not in ITEM:
            raise Unsupported(f"line {e[1]}: expected list, found {type_}")
        return type_, text, obligations

    def typed(self, e, env, wanted):
        type_, text, obligations = self.expr(e, env)
        if type_ != wanted:
            raise Unsupported(f"line {e[1]}: expected {wanted}, found {type_}")
        return text, obligations

    # Statements are compiled last to first, each knowing the label that follows it.  Scopes are resolved first, in
    # source order, by `scope`, which returns a function that emits the steps before a given label.
    def scope(self, block, env, returns, value):
        """block: statements.  returns: (variable, label of the end).  value: whether the block's tail is returned."""
        env, emitters = dict(env), []
        for statement in block:
            emitters.append(self.statement(statement, env, returns, value and statement is block[-1]))

        def emit(after):
            for emitter in reversed(emitters):
                after = emitter(after)
            return after
        return emit

    def statement(self, s, env, returns, last):
        kind, line = s[0], s[1]
        if kind == "let":
            type_, emit = self.value(s[3], env, returns)
            name = self.variable(s[2])
            env[s[2]] = (name, type_)
            return lambda after: emit(name, after)
        if kind == "assign":
            if s[2][0] != "var" or s[2][2] not in env:
                raise Unsupported(f"line {line}: assignment to something other than a local")
            name, wanted = env[s[2][2]]
            type_, emit = self.value(s[3], env, returns)
            if type_ != wanted:
                raise Unsupported(f"line {line}: a {type_} assigned to a {wanted}")
            return lambda after: emit(name, after)
        if kind in ("return", "tail"):
            if kind == "tail" and not last:
                raise Unsupported(f"line {line}: a value nothing uses")
            type_, emit = self.value(s[2], env, returns)
            if type_ != returns[2]:
                raise Unsupported(f"line {line}: returns a {type_}, not a {returns[2]}")
            return lambda after: emit(returns[0], returns[1]())
        if kind == "do":
            e = s[2]
            if e[0] != "method" or e[3][0] != "var" or e[3][2] not in env or env[e[3][2]][1] not in ITEM:
                raise Unsupported(f"line {line}: this expression statement")
            name, type_ = env[e[3][2]]
            if e[2] == "push" and len(e[4]) == 1:
                item, obligations = self.typed(e[4][0], env, ITEM[type_])
                return lambda after: self.node(line, obligations, {name: ("=", f"Append({name}, {item})")}, after)
            if e[2] == "sort_unstable_by" and type_ == "posts" and [a[0] for a in e[4]] == ["closure"]:
                return self.sort_by(line, name, e[4][0])
            if e[2] == "sort_unstable" and not e[4] and type_ == "list":
                return lambda after: self.node(line, [], {name: ("\\in", f"SortedPerms({name})")}, after)
            raise Unsupported(f"line {line}: .{e[2]}()")
        if kind == "if":
            type_, emit_test = self.value(s[2], env, returns)
            if type_ != "bool":
                raise Unsupported(f"line {line}: an `if` on a {type_}")
            then, other = self.scope(s[3], env, returns, last), self.scope(s[4], env, returns, last)
            if s[2][0] == "call":
                name = self.variable("test")

                def emit_call(after):
                    branch = self.node(line, [], {}, (name, then(after), other(after)))
                    return emit_test(name, branch)
                return emit_call
            test, obligations = self.typed(s[2], env, "bool")
            return lambda after: self.node(line, obligations, {}, (test, then(after), other(after)))
        if kind == "while":
            test, obligations = self.typed(s[2], env, "bool")
            loop = self.loop(first_variable(s[2]), env, line)
            if loop and self.root["total"] and loop["measure"] is None:
                raise Unsupported(f"line {line}: no measure for loop-{loop['name']}")
            body = self.scope(s[3], env, returns, False)

            def emit_while(after):
                head = self.node(line, obligations, {}, None)
                node = self.nodes[-1]
                if loop:
                    loop["head"] = head
                    if loop["measure"]:   # remembered while a pass runs, to compare at its end
                        node["updates"][loop["bound"]] = ("=", f"(IF {test} THEN {loop['measure']} ELSE Undef)")
                node["target"] = (test, body(head), after)
                return head
            return emit_while
        if kind == "for":
            type_, items, obligations = self.items(s[3], env)
            rest, item = self.variable(f"{s[2]}_iterator"), self.variable(s[2])
            loop = self.loop(s[2], {**env, f"{s[2]}-iterator": (rest, type_)}, line)
            if loop and loop["measure"]:
                raise Unsupported(f"line {line}: a `for` takes no measure here")
            body = self.scope(s[4], {**env, s[2]: (item, ITEM[type_])}, returns, False)

            def emit_for(after):
                head = self.node(line, [], {}, None)
                node = self.nodes[-1]
                if loop:
                    loop["head"] = head
                step = self.node(line, [], {item: ("=", f"Head({rest})"), rest: ("=", f"Tail({rest})")}, body(head))
                node["target"] = (f"{rest} # <<>>", step, after)
                return self.node(line, obligations, {rest: ("=", items)}, head)
            return emit_for
        raise Unsupported(f"line {line}: {kind}")

    def value(self, e, env, returns):
        """(type, emit): emit(variable, label) adds the steps that put e's value into the variable."""
        if e[0] != "call":
            type_, text, obligations = self.expr(e, env)
            return type_, lambda name, after: self.node(e[1], obligations, {name: ("=", text)}, after)
        callee = self.functions.get(e[2])
        if callee is None or len(callee["params"]) != len(e[3]):
            raise Unsupported(f"line {e[1]}: call of {e[2]}")
        if e[2] in returns[3]:
            raise Unsupported(f"line {e[1]}: recursion through {e[2]}")
        inner, copies, obligations = {}, {}, []
        for (param, wanted), arg in zip(callee["params"], e[3]):
            text, more = self.typed(arg, env, wanted)
            name = self.variable(f"{e[2]}_{param}")
            inner[param] = (name, wanted)
            copies[name] = ("=", text)
            obligations += more
        names = seen(inner)
        required = [(Clause(text, names, self.specs).tla(), f"{e[2]} called without its requires, line {e[1]}")
                    for text in callee["requires"]]
        if self.modular:
            wanted = callee["result"]
            promised = [Clause(text, {**names, "result": "r_"}, self.specs).tla() for text in callee["ensures"]]
            allowed = f"{{r_ \\in {DOMAINS[wanted]} : {f' {AND} '.join(promised) or 'TRUE'}}}"
            required.append((f"{allowed} # {{}}", f"no result in the bounds meets {e[2]}'s ensures, line {e[1]}"))
            return wanted, lambda name, after: self.node(e[1], obligations, copies, self.node(
                e[1], required, {name: ("\\in", allowed)}, after))
        target = {}
        inside = (Later(target, "name"), lambda: target["label"], callee["result"], returns[3] | {e[2]})
        body = self.scope(callee["body"], inner, inside, True)

        def emit(name, after):
            target["name"], target["label"] = name, after
            entry = body(None)
            return self.node(e[1], obligations, copies, self.node(e[1], required, {}, entry))
        return callee["result"], emit

    def module(self):
        root = self.root
        env = {name: (self.variable(name), type_) for name, type_ in root["params"]}
        params = [env[name][0] for name, _ in root["params"]]
        self.arguments = dict(env)
        result = self.variable("result")
        body = self.scope(root["body"], env, (result, lambda: "done", root["result"], frozenset({root["name"]})), True)
        start = body(None)
        if any(n["target"] is None or None in n["target"] for n in self.nodes if not isinstance(n["target"], str)):
            raise Unsupported(f"{root['name']}: a path does not return a value")
        names = seen(env)
        requires = [Clause(text, names, self.specs).tla() for text in root["requires"]]
        ensures = [Clause(text, {**names, "result": result}, self.specs).tla() for text in root["ensures"]]
        everything = ["pc", "fault", *self.variables]
        types = {env[name][0]: type_ for name, type_ in root["params"]}
        if self.modular:
            return self.inductive(env, start, requires, ensures, everything)
        lines = [f"---- MODULE {root['name']} ----", "(* Written by rattle2tla.py; do not edit. *)", "EXTENDS RattlePrelude", "",
                 f"VARIABLES {', '.join(everything)}", f"vars == <<{', '.join(everything)}>>", "", *self.spec_lines, "",
                 "Requires == " + (" /\\ ".join(requires) or "TRUE"), "", "Init ==", f'  /\\ pc = "{start}"', '  /\\ fault = "none"']
        lines += [f"  /\\ {v} \\in {DOMAINS[types[v]]}" if v in params else f"  /\\ {v} = Undef" for v in self.variables]
        lines += ["  /\\ Requires", ""]
        lines += self.steps()
        lines += ["Spec == Init /\\ [][Next]_vars /\\ WF_vars(Next)", "", 'NoFault == pc # "fault"',
                  'Ensures == pc = "done" => ' + ("(" + " /\\ ".join(ensures) + ")" if ensures else "TRUE"),
                  'Terminates == <>(pc = "done")', "===="]
        return "\n".join(lines) + "\n"

    def steps(self):
        lines = []
        for node in sorted(self.nodes, key=lambda n: (n["line"], n["label"])):
            lines += self.action(node) + [""]
        return lines + ["Next ==", *[f"  \\/ {n['label']}" for n in sorted(self.nodes, key=lambda n: (n["line"], n["label"]))], ""]

    def starts(self, scope, parts):
        """Conditions that give each variable of `scope` ([(variable, type)]) any value of its type that `parts` allow.
        Lists come first and each part is tested as soon as its variables have values, which only saves time."""
        out, given, left = [], set(), list(parts)
        for name, type_ in sorted(scope, key=lambda v: v[1] not in ITEM):
            out.append(f"{name} \\in {DOMAINS[type_]}")
            given.add(name)
            ready = [p for p in left if not (set(re.findall(r"\w+", p)) & set(self.variables)) - given]
            out += ready
            left = [p for p in left if p not in ready]
        if left:
            raise Unsupported(f"{self.root['name']}: {left[0]} is about something out of scope")
        return out + [f"{v} = Undef" for v in self.variables if v not in given]

    def inductive(self, env, start, requires, ensures, everything):
        root = self.root
        if self.invariants:
            raise Unsupported(f"{root['name']}: no loop for {', '.join(self.invariants)}")
        lines = [f"---- MODULE {root['name']}_inductive ----", "(* Written by rattle2tla.py; do not edit. *)", "EXTENDS RattlePrelude", "",
                 f"VARIABLES {', '.join(everything)}", f"vars == <<{', '.join(everything)}>>", "", *self.spec_lines, ""]
        entries = [("Entry", start, list(env.values()), requires)]
        for loop in self.loops:
            entries.append((f"Head_{loop['name']}", loop["head"], loop["scope"], loop["parts"]))
        for name, label, scope, parts in entries:
            lines += [f"{name} ==", f'  /\\ pc = "{label}"', '  /\\ fault = "none"', *[f"  /\\ {c}" for c in self.starts(scope, parts)], ""]
        lines += ["Init == " + " \\/ ".join(name for name, *_ in entries), "", *self.steps(),
                  "Spec == Init /\\ [][Next]_vars", "", 'NoFault == pc # "fault"',
                  'Ensures == pc = "done" => ' + ("(" + " /\\ ".join(ensures) + ")" if ensures else "TRUE")]
        for loop in self.loops:
            lines.append(f"Invariant_{loop['name']} == pc = \"{loop['head']}\" => ({f' {AND} '.join(loop['parts'])})")
            if loop["measure"]:
                lines.append(f"Measure_{loop['name']} == pc = \"{loop['head']}\" /\\ {loop['bound']} # Undef => "
                             f"{loop['measure']} < {loop['bound']}")
        return "\n".join([*lines, "===="]) + "\n"

    def action(self, node):
        out = [f"{node['label']} ==   \\* line {node['line']}", f'  /\\ pc = "{node["label"]}"']
        pad = "  "
        same = lambda names: "UNCHANGED <<" + ", ".join(names) + ">>"   # noqa: E731
        prefix = f"{pad}/\\ "
        for condition, wrong in node["obligations"]:
            out.append(f"{prefix}IF ~({condition})")
            out.append(f"{pad}   THEN pc' = \"fault\" /\\ fault' = \"{wrong}\" /\\ {same(self.variables)}")
            pad += "   "
            prefix = f"{pad}ELSE "
        target = node["target"]
        go = f'"{target}"' if isinstance(target, str) else f'IF {target[0]} THEN "{target[1]}" ELSE "{target[2]}"'
        updates = {str(k): v for k, v in node["updates"].items()}
        parts = [f"pc' = ({go})"] + [f"{name}' {sign} {text}" for name, (sign, text) in updates.items()]
        parts.append(same(["fault", *[v for v in self.variables if v not in updates]]))
        out.append(prefix + "(" + " /\\ ".join(parts) + ")" if node["obligations"] else prefix + " /\\ ".join(parts))
        return out


class Later:
    """The variable an inlined call's result goes to, known when its steps are emitted."""

    def __init__(self, target, key):
        self.target, self.key = target, key

    def __str__(self):
        return self.target[self.key]


def compile_inductive(source, specs_text, invariants_text):
    """{function name: its _inductive module}"""
    functions, given = parse_file(source), parse_invariants(invariants_text)
    specs, lines = compile_specs(specs_text)
    if set(given) - set(functions):
        raise Unsupported(f"invariants for {sorted(set(given) - set(functions))}, which the crate does not have")
    out = {}
    for name in functions:
        function = Function(functions, name, specs, given.get(name, {}))
        function.spec_lines = lines
        out[name] = function.module()
    return out


def compile_source(source, specs_text):
    """{function name: (TLA+ module, whether it is #[total])}"""
    functions = parse_file(source)
    specs, lines = compile_specs(specs_text)
    out = {}
    for name in functions:
        function = Function(functions, name, specs)
        function.spec_lines = lines
        out[name] = (function.module(), functions[name]["total"])
    return out


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    texts = []
    for path in sys.argv[1:4]:
        with open(path, encoding="utf-8") as handle:
            texts.append(handle.read())
    try:
        modules = {name: text for name, (text, _) in compile_source(*texts[:2]).items()}
        modules.update({f"{name}_inductive": text for name, text in compile_inductive(*texts).items()})
    except Unsupported as error:
        sys.exit(f"not in the subset: {error}")
    os.makedirs(sys.argv[4], exist_ok=True)
    for name, text in modules.items():
        with open(os.path.join(sys.argv[4], f"{name}.tla"), "w", encoding="utf-8") as handle:
            handle.write(text)
        print(os.path.join(sys.argv[4], f"{name}.tla"))


if __name__ == "__main__":
    main()
