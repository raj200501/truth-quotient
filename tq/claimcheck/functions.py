"""Which functions a change touches, and which of their lines changed."""
import ast
import difflib

from . import astutil


ACCESSORS = ("setter", "deleter")
DEEP = ("nested too deeply for the checker to compare (walking it reaches Python's recursion limit, as a long "
        "elif chain does); not checked")


def dump(node):
    """astutil.normalized_dump(node), or for a node nested too deeply for its recursive walks (RecursionError), a
    plain walk of its fields that has no depth limit, marked "deep:" (deep): one that sees formatting and
    docstrings as changes."""
    try:
        return astutil.normalized_dump(node)
    except RecursionError:
        return "deep:" + flat_dump(node)


def deep(text):
    """Whether a dump came from flat_dump (see dump)."""
    return text.startswith("deep:")


def flat_dump(node):
    """The node's type and fields, in order, positions left out: a walk with a stack of its own, not Python's."""
    out, stack = [], [(False, node)]
    while stack:
        closing, item = stack.pop()
        if closing:
            out.append(item)
        elif isinstance(item, ast.AST):
            out.append(type(item).__name__ + "(")
            stack.append((True, ")"))
            stack.extend((False, getattr(item, name, None)) for name in reversed(item._fields))
        elif isinstance(item, list):
            out.append("[")
            stack.append((True, "]"))
            stack.extend((False, value) for value in reversed(item))
        else:
            out.append(repr(item))
    return " ".join(out)


def accessor(member):
    """"setter" or "deleter" for a method decorated @name.setter / @name.deleter, else None."""
    for decorator in member.decorator_list:
        if isinstance(decorator, ast.Attribute) and decorator.attr in ACCESSORS and isinstance(decorator.value, ast.Name) \
                and decorator.value.id == member.name:
            return decorator.attr
    return None


def classes(tree):
    """qualname -> ClassDef for module-level classes and the classes nested in them."""
    out = {}

    def visit(node, prefix):
        out[prefix] = node
        for member in node.body:
            if isinstance(member, ast.ClassDef):
                visit(member, f"{prefix}.{member.name}")
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            visit(node, node.name)
    return out


def definitions(tree):
    """qualname -> node for module-level functions and the methods of classes, nested classes
    included.  A property's setter and deleter are "Class.name.setter" and "Class.name.deleter"
    (the getter keeps "Class.name")."""
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = node
    for qualname, cls in classes(tree).items():
        for member in cls.body:
            if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = accessor(member)
                out[f"{qualname}.{member.name}" + (f".{kind}" if kind else "")] = member
    return out


def owner_class(qualname, class_names):
    """The class a method's qualname belongs to (the longest prefix that names a class), or None."""
    parts = qualname.split(".")
    for end in range(len(parts) - 1, 0, -1):
        prefix = ".".join(parts[:end])
        if prefix in class_names:
            return prefix
    return None


def span(node):
    first, last = astutil.statement_span(node)
    return first, last


def docstring_lines(node):
    """Lines of docstrings inside a definition (they never execute as code)."""
    out = set()
    for child in ast.walk(node):
        body = getattr(child, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                and isinstance(body[0].value.value, str):
            out.update(range(body[0].lineno, body[0].end_lineno + 1))
    return out


def changed_lines(old_lines, new_lines, old_node, new_node):
    """Absolute line numbers of changed lines in each version of a definition (docstrings and comments left out)."""
    o_first, o_last = span(old_node)
    n_first, n_last = span(new_node)
    o_doc, n_doc = docstring_lines(old_node), docstring_lines(new_node)
    a = [line.strip() for line in old_lines[o_first - 1:o_last]]
    b = [line.strip() for line in new_lines[n_first - 1:n_last]]
    old_changed, new_changed = set(), set()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        old_changed.update(o_first + i for i in range(i1, i2) if a[i] and not a[i].startswith("#"))
        new_changed.update(n_first + j for j in range(j1, j2) if b[j] and not b[j].startswith("#"))
    return sorted(old_changed - o_doc), sorted(new_changed - n_doc)


def signature(node):
    args = node.args
    return {
        "positional": [a.arg for a in args.posonlyargs + args.args],
        "defaults": len(args.defaults),
        "kwonly": [a.arg for a in args.kwonlyargs],
        "kwonly_required": [a.arg for a, d in zip(args.kwonlyargs, args.kw_defaults) if d is None],
        "vararg": args.vararg.arg if args.vararg else None,
        "kwarg": args.kwarg.arg if args.kwarg else None,
    }


def compatible(old, new):
    """Can every call that suits the old signature be made to the new one, by the same names?"""
    so, sn = signature(old), signature(new)
    required_new = sn["positional"][:len(sn["positional"]) - sn["defaults"]]
    if sn["positional"][:len(so["positional"])] != so["positional"]:
        return False, "parameters renamed, reordered or removed"
    if len(required_new) > len(so["positional"]):
        return False, "new required parameter"
    if set(sn["kwonly_required"]) - set(so["kwonly"]):
        return False, "new required keyword-only parameter"
    if set(so["kwonly"]) - set(sn["kwonly"]) and not sn["kwarg"]:
        return False, "keyword-only parameter removed"
    if so["vararg"] and not sn["vararg"]:
        return False, "*args removed"
    return True, None


MAX_AFFECTED = 10


def import_origins(tree):
    """name -> top-level module it is imported from (absolute imports at module level)."""
    out = {}
    for statement in tree.body:
        if isinstance(statement, ast.Import):
            for alias in statement.names:
                out[alias.asname or alias.name.split(".")[0]] = alias.name.split(".")[0]
        elif isinstance(statement, ast.ImportFrom) and not statement.level and statement.module:
            for alias in statement.names:
                if alias.name != "*":
                    out[alias.asname or alias.name] = statement.module.split(".")[0]
    return out


def module_state(tree):
    """(name -> dumps of the module-level statements binding it, root -> dumps of statements that only change state)."""
    bound, effects = {}, {}
    for statement in tree.body:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        found = dump(statement)
        names = astutil.binds(statement)
        for name in names:
            bound.setdefault(name, []).append(found)
        if not names:
            for root in astutil.mutated_roots(statement):
                effects.setdefault(root, []).append(found)
    return bound, effects


def changed_module_names(old_tree, new_tree):
    """Module-level names whose value or state a change alters outside any function.

    `RATE = 0.07` -> `RATE = 0.08` changes RATE.  A statement that only changes
    state (`getcontext().prec = 5`, `random.seed(1)`) changes its root and, when the
    root comes from an imported module, every name imported from that module.
    """
    old_bound, old_effects = module_state(old_tree)
    new_bound, new_effects = module_state(new_tree)
    changed = {n for n in set(old_bound) | set(new_bound) if old_bound.get(n) != new_bound.get(n)}
    roots = {r for r in set(old_effects) | set(new_effects) if old_effects.get(r) != new_effects.get(r)}
    origins = {**import_origins(old_tree), **import_origins(new_tree)}
    for root in roots:
        changed.add(root)
        origin = origins.get(root)
        if origin:
            changed |= {name for name, module in origins.items() if module == origin}
    return changed


def class_header(node):
    """A class's bases, keywords, decorators and class-level statements other than definitions."""
    body = [s for s in node.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and not (isinstance(s, ast.Expr) and isinstance(getattr(s, "value", None), ast.Constant) and isinstance(s.value.value, str))]
    parts = node.bases + [k.value for k in node.keywords] + node.decorator_list + body
    return [dump(p) for p in parts] + [k.arg for k in node.keywords]


def class_bindings(node):
    """name -> dumps of the class-body statements binding it (nested classes and annotated fields
    included), and "<header>" -> the bases, keywords, decorators and statements that bind nothing."""
    out = {}
    header = [dump(p) for p in node.bases + [k.value for k in node.keywords] + node.decorator_list]
    header += [k.arg or "**" for k in node.keywords]
    for statement in node.body:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str):
            continue
        found = dump(statement)
        names = astutil.binds(statement)
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            names = {statement.target.id}   # a dataclass field, with or without a default
        for name in names:
            out.setdefault(name, []).append(found)
        if not names:
            header.append(found)
    out["<header>"] = header
    return out


def changed_class_attributes(old_tree, new_tree):
    """class qualname -> names bound in its body whose statements changed ("<header>" when its
    bases, keywords, decorators or other class-level statements changed)."""
    old, new = classes(old_tree), classes(new_tree)
    out = {}
    for name in set(old) & set(new):
        a, b = class_bindings(old[name]), class_bindings(new[name])
        changed = {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
        if changed:
            out[name] = changed
    return out


def module_bases(tree, class_names):
    """class qualname -> qualnames of the classes in this module it inherits from (by plain name)."""
    nodes = classes(tree)
    out = {}
    for qualname, node in nodes.items():
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name) and base.id in class_names:
                bases.append(base.id)
        out[qualname] = bases
    return out


def attribute_reads(node, owners):
    """{attribute: {line, ...}} for owner.attribute in a definition, owner one of `owners`."""
    out = {}
    for child in ast.walk(node):
        if isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name) and child.value.id in owners:
            out.setdefault(child.attr, set()).add(child.lineno)
    return out


def class_via(name, node, owner, class_attrs, bases):
    """(names, lines) a method's unchanged code depends on through its class: class attributes the
    change altered that it reads through self, cls or the class, or every line when the class's
    bases, decorators or field declarations changed."""
    attrs = set(class_attrs.get(owner, ()))
    for base in bases.get(owner, ()):
        attrs |= class_attrs.get(base, set())
    if not attrs:
        return [], set()
    if "<header>" in attrs:
        first = node.body[0] if node.body else node
        return [f"class {owner}"], set(range(first.lineno, (getattr(first, "end_lineno", None) or first.lineno) + 1))
    args = node.args.posonlyargs + node.args.args
    owners = {"self", "cls", owner.split(".")[-1]} | ({args[0].arg} if args else set())
    reads = attribute_reads(node, owners)
    hit = sorted(set(reads) & attrs)
    return [f"{owner}.{a}" for a in hit], set().union(*(reads[a] for a in hit)) if hit else set()


def changed_class_headers(old_tree, new_tree):
    old = {s.name: s for s in old_tree.body if isinstance(s, ast.ClassDef)}
    new = {s.name: s for s in new_tree.body if isinstance(s, ast.ClassDef)}
    return {name for name in set(old) & set(new) if class_header(old[name]) != class_header(new[name])}


def global_reads(node):
    """Lines of a definition that read each name: {name: {line, ...}} (loads only)."""
    out = {}
    for child in ast.walk(node):
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
            out.setdefault(child.id, set()).add(child.lineno)
    return out


def parse_failure(error):
    """Why Python could not parse a version of a file, in words for a report."""
    if isinstance(error, SyntaxError):
        return f"the file could not be parsed: {error}"
    return f"the file could not be parsed: it is nested too deeply for Python to parse ({type(error).__name__})"


def changes(old_source, new_source):
    """Definitions that differ between two versions of a module (ignoring docstrings and formatting).

    Besides definitions whose own code changed (modified, renamed), a definition
    whose code is unchanged but that reads a module-level name the change altered
    (a constant, an import, a setting such as getcontext().prec) is reported as
    `affected`; its "changed lines" are the lines that read the altered names.
    """
    try:
        old_tree = ast.parse(old_source or "")
        new_tree = ast.parse(new_source or "")
    except (SyntaxError, RecursionError, MemoryError) as error:   # (the last two for nesting Python cannot parse)
        return [{"qualname": None, "status": "unparsable", "reason": parse_failure(error)}]
    old_defs, new_defs = definitions(old_tree), definitions(new_tree)
    dumps = {}   # each definition's dump, made once (see dump)
    text = lambda node: dumps[id(node)] if id(node) in dumps else dumps.setdefault(id(node), dump(node))
    old_lines = (old_source or "").splitlines()
    new_lines = (new_source or "").splitlines()
    out = []
    altered = changed_module_names(old_tree, new_tree)
    # Top-level functions and classes whose code changed: a definition decorated with one of
    # them is wrapped differently, though its own code is the same.
    changed_top = {name for name in set(old_defs) & set(new_defs)
                   if "." not in name and text(old_defs[name]) != text(new_defs[name])}
    # A class whose bases, decorators or class-level statements changed (class ConfigError(ValueError)
    # -> class ConfigError(Exception), @enum.unique added) changes what every reader of its name gets.
    module_altered = set(altered)
    altered |= changed_class_headers(old_tree, new_tree)
    # Class attributes a change altered (TAX = 0.2 -> 0.25, a list moved into the class body, a nested
    # class): methods whose own code is unchanged but that read them through self, cls or the class.
    class_attrs = changed_class_attributes(old_tree, new_tree)
    old_classes = set(classes(old_tree))
    bases = module_bases(old_tree, old_classes)
    affected = 0
    skipped_affected = []
    for name in sorted(set(old_defs) & set(new_defs)):
        o, n = old_defs[name], new_defs[name]
        too_deep = deep(text(o)) or deep(text(n))
        if text(o) == text(n):
            reads = global_reads(o)
            via = sorted(set(reads) & altered - {a.arg for a in ast.walk(o.args) if isinstance(a, ast.arg)})
            decorators = set()
            for decorator in getattr(o, "decorator_list", []):
                decorators |= set(global_reads(decorator))
            via += sorted((decorators & changed_top) - set(via))
            owner = owner_class(name, old_classes)
            cls_via, cls_lines = class_via(name, o, owner, class_attrs, bases) if owner else ([], set())
            via += [v for v in cls_via if v not in via]
            if via and too_deep:
                out.append({"qualname": name, "status": "unparsable", "reason": DEEP})
                continue
            if via and affected >= MAX_AFFECTED:
                skipped_affected.append(name)
            elif via:
                affected += 1
                old_read = sorted(set().union(*(reads.get(v, set()) for v in via)) | cls_lines)
                new_reads = global_reads(n)
                _, new_cls_lines = class_via(name, n, owner, class_attrs, bases) if owner else ([], set())
                new_read = sorted(set().union(*(new_reads.get(v, set()) for v in via)) | new_cls_lines)
                out.append({"qualname": name, "new_qualname": name, "status": "affected", "old": o, "new": n,
                            "changed_old": old_read, "changed_new": new_read, "via": via})
                continue
            if ast.get_source_segment(old_source, o) != ast.get_source_segment(new_source, n):
                out.append({"qualname": name, "status": "cosmetic", "old": o, "new": n})
            continue
        if too_deep:
            out.append({"qualname": name, "status": "unparsable", "reason": DEEP})
            continue
        lines_old, lines_new = changed_lines(old_lines, new_lines, o, n)
        out.append({"qualname": name, "new_qualname": name, "status": "modified", "old": o, "new": n,
                    "changed_old": lines_old, "changed_new": lines_new})
    removed = sorted(set(old_defs) - set(new_defs))
    added = sorted(set(new_defs) - set(old_defs))
    # A rename keeps the class, the parameters and most of the body.
    for name in list(removed):
        best, best_ratio = None, 0.0
        o = old_defs[name]
        for other in added:
            n = new_defs[other]
            if name.rpartition(".")[0] != other.rpartition(".")[0]:
                continue
            if signature(o)["positional"] != signature(n)["positional"]:
                continue
            if deep(text(o)) or deep(text(n)):
                continue
            ratio = difflib.SequenceMatcher(a=text(o), b=text(n), autojunk=False).ratio()
            if ratio > best_ratio:
                best, best_ratio = other, ratio
        if best is not None and best_ratio >= 0.7:
            n = new_defs[best]
            lines_old, lines_new = changed_lines(old_lines, new_lines, o, n)
            out.append({"qualname": name, "new_qualname": best, "status": "renamed", "old": o, "new": n,
                        "changed_old": lines_old, "changed_new": lines_new, "similarity": round(best_ratio, 3)})
            removed.remove(name)
            added.remove(best)
    # A method moved up into a base class (Square.label -> Shape.label, with Square(Shape)): instances
    # of the subclass still have it, so the subclass's method is compared with the one it now inherits.
    new_classes = set(classes(new_tree))
    new_bases = module_bases(new_tree, new_classes)
    for name in list(removed):
        cls, _, method = name.rpartition(".")
        if not cls or cls not in new_classes or "." in method:
            continue
        for base in new_bases.get(cls, []):
            moved = f"{base}.{method}"
            if moved in added and signature(old_defs[name])["positional"] == signature(new_defs[moved])["positional"]:
                o, n = old_defs[name], new_defs[moved]
                body = lambda node: sorted(set(range(span(node)[0] + 1, span(node)[1] + 1)) - docstring_lines(node)) or [span(node)[0]]
                out.append({"qualname": name, "new_qualname": name, "status": "modified", "old": o, "new": n,
                            "changed_old": body(o), "changed_new": body(n), "moved_to": moved})
                removed.remove(name)
                break
    out += [{"qualname": name, "status": "removed"} for name in removed]
    out += [{"qualname": name, "status": "added"} for name in added]
    out += uncovered(old_tree, new_tree, out, module_altered, skipped_affected)
    return out


def uncovered(old_tree, new_tree, rows, module_altered, skipped_affected):
    """Changes no reported definition accounts for, so that a change is never passed over in silence:
    a class whose class-level code changed but none of whose methods depends on what changed,
    a module-level name no function in the file reads, more affected definitions than are checked."""
    out = []
    covered = {r["qualname"].split(".")[0] for r in rows if r.get("qualname") and r["status"] != "cosmetic"}
    read = set()
    for r in rows:
        read |= set(r.get("via") or ())
        for key in ("old", "new"):
            if isinstance(r.get(key), ast.AST) and r["status"] in ("modified", "renamed", "affected"):
                read |= set(global_reads(r[key]))
    imported = set()
    for tree in (old_tree, new_tree):
        for statement in tree.body:
            if isinstance(statement, (ast.Import, ast.ImportFrom)):
                imported |= astutil.binds(statement)
    old_top = {s.name: s for s in old_tree.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    new_top = {s.name: s for s in new_tree.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    for name in sorted(set(old_top) & set(new_top)):
        if name in covered or dump(old_top[name]) == dump(new_top[name]):
            continue
        if isinstance(old_top[name], ast.ClassDef):
            out.append({"qualname": name, "status": "uncovered",
                        "reason": "class-level code changed (attributes, decorators, bases or nested classes) and no method "
                                  "in this file depends on what changed; not checked"})
    for name in sorted(module_altered - read - imported):
        if name in old_top or name in new_top:
            continue
        out.append({"qualname": name, "status": "uncovered",
                    "reason": "module-level name changed and no function in this file reads it (other files may); not checked"})
    settings = [[dump(tree.body[i]) for i in astutil.setting_statements(tree.body)]
                for tree in (old_tree, new_tree)]
    if settings[0] != settings[1]:   # named by the settings the changed statements name (all of them if none)
        changed = (set(settings[0]) ^ set(settings[1])) or set(settings[0] + settings[1])
        every = {f"{module}.{name}": name for table in (astutil.PROCESS_SETTINGS, astutil.PROCESS_HOOKS)
                 for module, names in table.items() for name in names}
        names = sorted(full for full, name in every.items() if any(name in dump for dump in changed)) or sorted(every)
        out.append({"qualname": ", ".join(names), "status": "uncovered",
                    "reason": "a module-level interpreter setting changed; it changes how all of the program's code "
                              "runs, and only the definitions reported for this file were run with it"})
    if skipped_affected:
        out.append({"qualname": ", ".join(skipped_affected[:5]) + (" ..." if len(skipped_affected) > 5 else ""),
                    "status": "uncovered", "skipped": len(skipped_affected),
                    "reason": f"{len(skipped_affected)} more definition(s) read changed names; only {MAX_AFFECTED} are checked"})
    return out
