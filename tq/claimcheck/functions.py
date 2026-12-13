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


def changes(old_source, new_source):
    """Definitions that differ between two versions of a module (ignoring docstrings and formatting)."""
    try:
        old_tree = ast.parse(old_source or "")
        new_tree = ast.parse(new_source or "")
    except SyntaxError as error:
        return [{"qualname": None, "status": "unparsable", "reason": str(error)}]
    old_defs, new_defs = definitions(old_tree), definitions(new_tree)
    old_lines = (old_source or "").splitlines()
    new_lines = (new_source or "").splitlines()
    out = []
    for name in sorted(set(old_defs) & set(new_defs)):
        o, n = old_defs[name], new_defs[name]
        if astutil.normalized_dump(o) == astutil.normalized_dump(n):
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
