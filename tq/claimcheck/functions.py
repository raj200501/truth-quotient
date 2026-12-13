"""Which functions a change touches, and which of their lines changed."""
import ast
import difflib

from . import astutil


def definitions(tree):
    """qualname -> node for module-level functions and methods of module-level classes."""
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = node
        elif isinstance(node, ast.ClassDef):
            for member in node.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out[f"{node.name}.{member.name}"] = member
    return out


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
        dump = astutil.normalized_dump(statement)
        names = astutil.binds(statement)
        for name in names:
            bound.setdefault(name, []).append(dump)
        if not names:
            for root in astutil.mutated_roots(statement):
                effects.setdefault(root, []).append(dump)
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
    return [astutil.normalized_dump(p) for p in parts] + [k.arg for k in node.keywords]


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
    except SyntaxError as error:
        return [{"qualname": None, "status": "unparsable", "reason": str(error)}]
    old_defs, new_defs = definitions(old_tree), definitions(new_tree)
    old_lines = (old_source or "").splitlines()
    new_lines = (new_source or "").splitlines()
    out = []
    altered = changed_module_names(old_tree, new_tree)
    # Top-level functions and classes whose code changed: a definition decorated with one of
    # them is wrapped differently, though its own code is the same.
    changed_top = {name for name in set(old_defs) & set(new_defs)
                   if "." not in name and astutil.normalized_dump(old_defs[name]) != astutil.normalized_dump(new_defs[name])}
    # A class whose bases, decorators or class-level statements changed (class ConfigError(ValueError)
    # -> class ConfigError(Exception), @enum.unique added) changes what every reader of its name gets.
    altered |= changed_class_headers(old_tree, new_tree)
    affected = 0
    for name in sorted(set(old_defs) & set(new_defs)):
        o, n = old_defs[name], new_defs[name]
        if astutil.normalized_dump(o) == astutil.normalized_dump(n):
            reads = global_reads(o)
            via = sorted(set(reads) & altered - {a.arg for a in ast.walk(o.args) if isinstance(a, ast.arg)})
            decorators = set()
            for decorator in getattr(o, "decorator_list", []):
                decorators |= set(global_reads(decorator))
            via += sorted((decorators & changed_top) - set(via))
            if via and affected < MAX_AFFECTED:
                affected += 1
                old_read = sorted(set().union(*(reads[v] for v in via)))
                new_reads = global_reads(n)
                new_read = sorted(set().union(*(new_reads.get(v, set()) for v in via)))
                out.append({"qualname": name, "new_qualname": name, "status": "affected", "old": o, "new": n,
                            "changed_old": old_read, "changed_new": new_read, "via": via})
                continue
            if ast.get_source_segment(old_source, o) != ast.get_source_segment(new_source, n):
                out.append({"qualname": name, "status": "cosmetic", "old": o, "new": n})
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
            ratio = difflib.SequenceMatcher(a=astutil.normalized_dump(o), b=astutil.normalized_dump(n), autojunk=False).ratio()
            if ratio > best_ratio:
                best, best_ratio = other, ratio
        if best is not None and best_ratio >= 0.7:
            n = new_defs[best]
            lines_old, lines_new = changed_lines(old_lines, new_lines, o, n)
            out.append({"qualname": name, "new_qualname": best, "status": "renamed", "old": o, "new": n,
                        "changed_old": lines_old, "changed_new": lines_new, "similarity": round(best_ratio, 3)})
            removed.remove(name)
            added.remove(best)
    out += [{"qualname": name, "status": "removed"} for name in removed]
    out += [{"qualname": name, "status": "added"} for name in added]
    return out
