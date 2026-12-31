"""Clean up control flow in any function, by editing only the lines concerned.  As in rules.py, no edit has to be right:
the result is parsed again and compared with the old version, and it stays only if that is proved."""
import ast
import functools
import io
import re
import tokenize

from .flow import JUMPS, gives_bool, leaves, scope
from .model import source_lines


class Source:
    def __init__(self, text):
        self.lines = source_lines(text)
        self.comments, self.notes = set(), []   # the lines that have one, and what they say
        self.inside, opened = set(), []   # the lines that start inside a string: what they start with is part of it
        for t in tokenize.generate_tokens(io.StringIO(text).readline):
            kind = tokenize.tok_name[t.type]
            if t.type == tokenize.COMMENT:
                self.comments.add(t.start[0])
                self.notes.append(t.string)
            elif kind == "STRING":
                self.inside.update(range(t.start[0] + 1, t.end[0] + 1))
            elif kind in ("FSTRING_START", "TSTRING_START"):   # from Python 3.12 on; one may be in another
                opened.append(t.start[0])
            elif kind in ("FSTRING_END", "TSTRING_END"):
                self.inside.update(range(opened.pop() + 1, t.end[0] + 1))

    def segment(self, node):
        """The source of an expression, on the lines that it is on.  Columns count bytes."""
        first, last = node.lineno - 1, node.end_lineno - 1
        if first == last:
            return self.lines[first].encode()[node.col_offset:node.end_col_offset].decode()
        parts = [self.lines[first].encode()[node.col_offset:].decode(), *self.lines[first + 1:last], self.lines[last].encode()[:node.end_col_offset].decode()]
        return "".join(parts)

    def alone(self, node):
        """Whether a statement has its lines to itself."""
        first, last = self.lines[node.lineno - 1], self.lines[node.end_lineno - 1]
        rest = last.encode()[node.end_col_offset:].decode().strip()
        return not first.encode()[:node.col_offset].strip() and (not rest or rest.startswith("#"))

    def commented(self, first, last):
        return any(n in self.comments for n in range(first, last + 1))


def block_lists(function):
    """Every block of a function, not those of functions and classes in it, with the statement it belongs to."""
    todo = [(function, "body", function.body)]
    while todo:
        owner, part, block = todo.pop()
        yield owner, part, block
        for s in block:
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            for name in ("body", "orelse", "finalbody"):
                if getattr(s, name, None):
                    todo.append((s, name, getattr(s, name)))
            for h in [*getattr(s, "handlers", ()), *getattr(s, "cases", ())]:
                todo.append((h, "body", h.body))


def constant(s, kind):
    return isinstance(s, ast.Return) and isinstance(s.value, ast.Constant) and type(s.value.value) is kind


def is_elif(source, s):
    return source.lines[s.lineno - 1].encode()[s.col_offset:].startswith(b"elif")


def read_by_checkers(test):
    """A type checker works these out: `if sys.version_info >= (3, 14)`, `if TYPE_CHECKING`, .."""
    return any(isinstance(n, ast.Attribute) and n.attr in ("version_info", "platform") and isinstance(n.value, ast.Name) and n.value.id == "sys"
               or getattr(n, "attr", getattr(n, "id", None)) in ("TYPE_CHECKING", "MYPY") for n in ast.walk(test))


def joined(source, tests, word):
    """The tests with and/or between them, each in parentheses if it needs them; None if they don't fit on one line."""
    if any(map(read_by_checkers, tests)):
        return None
    loose = (ast.IfExp, ast.Lambda, ast.NamedExpr, *((ast.BoolOp,)))
    out = []
    for t in tests:
        if t.lineno != t.end_lineno:
            return None
        same = isinstance(t, ast.BoolOp) and isinstance(t.op, ast.And if word == "and" else ast.Or)
        out.append(f"({source.segment(t)})" if isinstance(t, loose) and not same else source.segment(t))
    return f" {word} ".join(out)


def opposite(source, t):
    """`x not in y` for `x in y`, with everything around the operator as it is."""
    line, a, b = source.lines[t.lineno - 1].encode(), t.left.end_col_offset, t.comparators[0].col_offset
    between = re.sub(r"\b(in|is)\b", lambda m: "not in" if m[1] == "in" else "is not", line[a:b].decode(), count=1)
    return line[t.col_offset:a].decode() + between + line[b:t.end_col_offset].decode()


def expressions(function):
    """Every expression of a function, not those of functions and classes in it, or in f"..": f"{x=}" and t"{x}" give the text of x too."""
    todo = [s for s in function.body]
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.JoinedStr, getattr(ast, "TemplateStr", ast.JoinedStr))):   # t".." is new in Python 3.14
            continue
        if isinstance(n, ast.expr):
            yield n
        todo += ast.iter_child_nodes(n)


def negated(source, t):
    if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.Not):
        return source.segment(t.operand)
    if isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], (ast.In, ast.Is)) and t.lineno == t.end_lineno:
        return opposite(source, t)
    text = source.segment(t)
    return f"not ({text})" if isinstance(t, (ast.BoolOp, ast.Compare, ast.IfExp, ast.NamedExpr, ast.Lambda)) else f"not {text}"


def edits(source, function, rebound, width):
    """(what, first line, last line, new lines), each of which could be done now"""
    for n in expressions(function):
        if (isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not) and isinstance(n.operand, ast.Compare) and len(n.operand.ops) == 1
                and isinstance(n.operand.ops[0], (ast.In, ast.Is)) and n.lineno == n.end_lineno):
            line = source.lines[n.lineno - 1].encode()
            if re.match(rb"\w", line[n.end_col_offset:]):
                continue    # not(x in y)else
            yield "not x in y", n.lineno, n.lineno, [(line[:n.col_offset] + opposite(source, n.operand).encode() + line[n.end_col_offset:]).decode()]
    for owner, part, block in block_lists(function):
        for i, s in enumerate(block):
            pad = source.lines[s.lineno - 1][:len(source.lines[s.lineno - 1]) - len(source.lines[s.lineno - 1].lstrip())]
            if not source.alone(s):
                continue
            rest, noted = block[i + 1:], source.commented(s.lineno, s.end_lineno)   # a comment on its line would go with it
            if isinstance(s, JUMPS) and rest and all(source.alone(r) for r in rest):
                if not source.commented(s.end_lineno + 1, rest[-1].end_lineno):
                    yield "statements that never run", s.end_lineno + 1, rest[-1].end_lineno, []
            if isinstance(s, ast.Pass) and len(block) > 1 and not noted:
                yield "pass for nothing", s.lineno, s.lineno, []
            if isinstance(s, ast.Return) and s.value is None and owner is function and not rest and not noted \
                    and len(block) > 1 + (ast.get_docstring(function, clean=False) is not None):
                yield "a return at the end for nothing", s.lineno, s.lineno, []
            if isinstance(s, ast.Continue) and isinstance(owner, (ast.For, ast.AsyncFor, ast.While)) and part == "body" and not rest and len(block) > 1 and not noted:
                yield "a continue at the end for nothing", s.lineno, s.lineno, []
            if not isinstance(s, ast.If) or is_elif(source, s):
                continue
            head = s.body[0].lineno - 1
            simple = s.body[0].lineno > s.test.end_lineno and s.test.lineno == s.test.end_lineno == s.lineno
            inner = s.body[0]
            if (simple and not s.orelse and len(s.body) == 1 and isinstance(inner, ast.If) and not inner.orelse and source.alone(inner)
                    and inner.body[0].lineno > inner.test.end_lineno and inner.test.end_lineno == inner.lineno):
                tests = joined(source, [s.test, inner.test], "and")
                shift = inner.col_offset - s.col_offset
                body = source.lines[inner.lineno:s.end_lineno]
                text = any(n in source.inside for n in range(s.lineno, s.end_lineno + 1))
                notes = [line[shift:] for n, line in enumerate(source.lines[s.lineno:inner.lineno - 1], s.lineno + 1) if line.strip()]
                if (tests and not text and s.lineno not in source.comments and inner.lineno not in source.comments
                        and wide(pad) + len(tests) + 4 <= width and movable(body + notes, shift, pad, source.lines[inner.lineno - 1])):
                    yield "nested ifs", s.lineno, s.end_lineno, notes_dedented(notes, pad) + [f"{pad}if {tests}:\n"] + [
                        line[shift:] if line.strip() else line for line in body]
            after = s.orelse if s.orelse else rest[:1]
            if len(s.body) == len(after) == 1 and constant(inner, bool) and constant(after[0], bool) and inner.value.value != after[0].value.value:
                value = source.segment(s.test) if inner.value.value else negated(source, s.test)
                if not inner.value.value and isinstance(s.test, ast.UnaryOp) and not gives_bool(s.test.operand, rebound):
                    continue    # `not f(x)` is True or False, but f(x) may be anything
                last = after[0].end_lineno
                if (gives_bool(s.test, rebound) and s.test.lineno == s.test.end_lineno and not source.commented(s.lineno, last)
                        and wide(pad) + len(value) + 7 <= width):
                    yield "an if that returns True or False", s.lineno, last, [f"{pad}return {value}\n"]
            if s.orelse and leaves(s.body) and not for_type_checkers(s):
                yield from after_leaving(source, s)
            if s.orelse and all(isinstance(t, ast.Pass) for t in s.orelse) and not is_else_if(source, s):
                start = s.body[-1].end_lineno + 1
                if not source.commented(start, s.end_lineno):
                    yield "an empty else", start, s.end_lineno, []
            if s.orelse and simple and len(s.body) == 1 and isinstance(inner, ast.Pass) and not is_else_if(source, s):
                first = s.orelse[0].lineno
                text = negated(source, s.test)
                if not source.commented(s.lineno, first - 1) and wide(pad) + len(text) + 4 <= width:
                    yield "an empty if", s.lineno, first - 1, [f"{pad}if {text}:\n"]
            if s.orelse and is_else_if(source, s) and simple:
                other = s.orelse[0]
                if [ast.dump(t) for t in s.body] == [ast.dump(t) for t in other.body] and other.test.end_lineno == other.lineno and other.body[0].lineno > other.lineno:
                    tests = joined(source, [s.test, other.test], "or")
                    if tests and not source.commented(s.lineno, other.lineno) and wide(pad) + len(tests) + 4 <= width and head:
                        yield "two branches that do the same", s.lineno, other.lineno, [f"{pad}if {tests}:\n"]


def for_type_checkers(s):
    """Whether a type checker needs the `else`: it reads `if sys.version_info >= (3, 14): .. else: ..` for one of the two alone, and
    takes a function that both branches define for one, but for a second one if it comes after the `if`."""
    if read_by_checkers(s.test):
        return True
    made, other = ({n.name for t in branch for n in ast.walk(t) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))} for branch in (s.body, s.orelse))
    return bool(made & other)


def after_leaving(source, s):
    """`elif` and `else` after a branch that has already returned, raised or left the loop."""
    what, other = "an else after a branch that leaves", s.orelse[0]
    if is_else_if(source, s):
        line = source.lines[other.lineno - 1]
        yield what, other.lineno, other.lineno, [line.replace("elif", "if", 1)]
        return
    at = [n for n in range(s.body[-1].end_lineno + 1, other.lineno) if source.lines[n - 1].strip() == "else:"]
    shift, last = other.col_offset - s.col_offset, s.end_lineno
    while last < len(source.lines) and source.lines[last].lstrip().startswith("#") and not source.lines[last][:other.col_offset].strip():
        last += 1
    if len(at) != 1 or not all(source.alone(t) for t in s.orelse):
        return
    body = source.lines[at[0]:last]
    if (any(n in source.inside for n in range(at[0], last + 1))
            or not movable(body, shift, source.lines[s.lineno - 1][:s.col_offset], source.lines[other.lineno - 1])):
        return
    yield what, at[0], last, [line[shift:] if line.strip() else line for line in body]


def notes_dedented(notes, pad):
    return [pad + n.lstrip() for n in notes]


def is_else_if(source, s):
    return len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If) and is_elif(source, s.orelse[0])


def functions(tree):
    """{qualified name: node} of every function in a file.  A name that is defined twice is numbered."""
    out = {}

    def visit(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name, n = prefix + child.name, 2
                if not isinstance(child, ast.ClassDef):
                    while name in out:
                        name, n = f"{prefix}{child.name}#{n}", n + 1
                    out[name] = child
                visit(child, name + ".")
            elif not isinstance(child, ast.expr):   # no function is inside an expression, and most of a file is expressions
                visit(child, prefix)
    visit(tree, "")
    return out


@functools.lru_cache(8)
def odd_layout(text):
    """Whether lines or columns don't count as they look: form feeds, mixed line ends, or blocks that are indented with tabs and others with spaces."""
    if "\f" in text or "\r" in text:
        return True
    if "\t" not in re.sub(r"\S.*", "", text):
        return False
    try:   # only what blocks are indented with: strings and lines that go on may have tabs as they like
        return len({c for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.INDENT for c in t.string}) > 1
    except (tokenize.TokenError, SyntaxError):
        return True


def movable(lines, shift, pad, inner):
    """Whether `shift` can be taken from the start of each line: they are indented there as the block is, and not with the other of tabs and spaces."""
    more = inner[len(pad):len(pad) + 1]
    return all(not line.strip() or line[:shift] == more * shift for line in lines)


def wide(pad):
    return len(pad.expandtabs(4))


def skipped(what, skip):
    return any(word in what for word in skip)


@functools.lru_cache(3)
def parsed(text):
    """What is made of a file, kept for the next question about it: nobody may change the nodes."""
    tree = ast.parse(text)
    return Source(text), functions(tree), tree


@functools.lru_cache(2)
def whole(text):
    """The same for a whole file, which the parts of it must not push out."""
    return parsed.__wrapped__(text)


def piece(text, name):
    """(first line, last line, the function's name there) of the part of a file to work on, as reading a long file again for
    each edit takes long: the top-level statement that the function is in, up to the next one.  Lines count from 0."""
    source, found, tree = whole(text)
    node, length = found[name], len(source.lines)
    first = [min([s.lineno, *(d.lineno for d in getattr(s, "decorator_list", ()))]) - 1 for s in tree.body]
    for s, start, end in zip(tree.body, first, [*first[1:], length]):
        if start < node.lineno <= s.end_lineno <= end:
            part = "".join(source.lines[start:end])
            for local, n in parsed(part)[1].items():
                if (n.lineno + start, n.col_offset) == (node.lineno, node.col_offset):
                    return start, end, local
    return 0, length, name


def parts(text):
    """[(the text of a part of a file, the line after it, {the function's name in the file: its name in the part})]: the parts are
    its top-level statements, each up to the next one, so that a long file isn't read again for each edit.  It is one part if they share lines."""
    source, found, tree = whole(text)
    first = [min([s.lineno, *(d.lineno for d in getattr(s, "decorator_list", ()))]) - 1 for s in tree.body]
    ends = [s.end_lineno for s in tree.body]
    everything = [(text, (), {n: n for n in found})]
    if not first or odd_layout(text) or any(end > start for end, start in zip(ends, first[1:])):
        return everything
    out, todo = [("".join(source.lines[:first[0]]), (), {})], list(found.items())
    for start, end in zip(first, [*first[1:], len(source.lines)]):
        part, names = "".join(source.lines[start:end]), {}
        if todo and todo[0][1].lineno <= end:
            here = {(n.lineno + start, n.col_offset): local for local, n in functions(ast.parse(part)).items()}
            while todo and todo[0][1].lineno <= end:
                name, node = todo.pop(0)
                if (node.lineno, node.col_offset) not in here:
                    return everything
                names[name] = here[node.lineno, node.col_offset]
        out.append((part, source.lines[end:end + 1], names))
    return everything if todo else out


def possible(text, name, rebound, width, skip=()):
    """Whether anything could be done, without reading the file again for each of its functions."""
    source, found, _ = whole(text)
    return any(not skipped(what, skip) for what, *_ in edits(source, found[name], rebound, width))


def tidy(text, name, rebound, width, skip=(), beyond=()):
    """(the file with one function tidied, what was done).  `beyond` is the line after it, if it is only a part of a file."""
    did = []
    if not possible(text, name, frozenset(rebound), width, skip):
        return text, did
    if odd_layout(text):
        return text, did   # lines or columns that don't count as they look
    start, end, name = piece(text, name)
    lines = whole(text)[0].lines
    before, text, after, after_it = "".join(lines[:start]), "".join(lines[start:end]), "".join(lines[end:]), lines[end:end + 1] or beyond
    for _ in range(200):
        source, found, _ = parsed(text)
        node = found[name]
        for what, first, last, new in edits(source, node, rebound, width):
            if skipped(what, skip):
                continue
            kept, following = source.lines[:first - 1], (source.lines[last:] or after_it)[:1]
            while not new and kept and not kept[-1].strip() and (not following or not following[0].strip()):
                kept.pop()   # the empty lines before what goes, if more come after it
            lines = kept + new + source.lines[last:]
            changed = "".join(lines)
            try:
                other, found, _ = parsed(changed)
            except SyntaxError:
                continue
            if sorted(other.notes) != sorted(source.notes):
                continue    # whichever rule it was: nobody asked for a comment to go
            if name in found and scope(found[name]) == scope(node):    # a yield that never runs still makes a generator
                text = changed
                did.append(what)
                break
        else:
            break
    return before + text + after, did
