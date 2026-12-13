"""Small AST helpers shared by the slicer (parent process) and the runner (sandbox)."""
import ast

IMPORT_ERRORS = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def target_names(target):
    """Names an assignment target binds (subscript and attribute targets bind none)."""
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, (ast.Tuple, ast.List)):
        out = set()
        for element in target.elts:
            out |= target_names(element)
        return out
    if isinstance(target, ast.Starred):
        return target_names(target.value)
    return set()


def binds(statement):
    """Module-level names a top-level statement can bind (or unbind)."""
    s = statement
    if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {s.name}
    if isinstance(s, ast.Import):
        return {(a.asname or a.name.split(".")[0]) for a in s.names}
    if isinstance(s, ast.ImportFrom):
        return {(a.asname or a.name) for a in s.names}
    if isinstance(s, ast.Assign):
        out = set()
        for target in s.targets:
            out |= target_names(target)
        return out | walrus_names(s.value)
    if isinstance(s, ast.AnnAssign):
        return target_names(s.target) if s.value is not None else set()
    if isinstance(s, ast.AugAssign):
        return target_names(s.target)
    if isinstance(s, ast.Delete):
        out = set()
        for target in s.targets:
            out |= target_names(target)
        return out
    if hasattr(ast, "TypeAlias") and isinstance(s, ast.TypeAlias):
        return {s.name.id}
    if isinstance(s, ast.Expr):
        return walrus_names(s.value)
    out = set()
    if isinstance(s, (ast.For, ast.AsyncFor)):
        out |= target_names(s.target)
    if isinstance(s, (ast.With, ast.AsyncWith)):
        for item in s.items:
            if item.optional_vars is not None:
                out |= target_names(item.optional_vars)
    if isinstance(s, (ast.Try, getattr(ast, "TryStar", ast.Try))):
        for handler in s.handlers:
            if handler.name:
                out.add(handler.name)
    if isinstance(s, (ast.If, ast.While)):
        out |= walrus_names(s.test)
    for field in ("body", "orelse", "finalbody"):
        for child in getattr(s, field, []) or []:
            out |= binds(child)
    for handler in getattr(s, "handlers", []) or []:
        for child in handler.body:
            out |= binds(child)
    if isinstance(s, ast.Match):
        for case in s.cases:
            for child in case.body:
                out |= binds(child)
            for node in ast.walk(case.pattern):
                if isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
                    out.add(node.name)
                if isinstance(node, ast.MatchMapping) and node.rest:
                    out.add(node.rest)
    return out


def walrus_names(node):
    if node is None:
        return set()
    return {n.target.id for n in ast.walk(node) if isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name)}


def root_name(node):
    while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
        node = node.func if isinstance(node, ast.Call) else node.value
    return node.id if isinstance(node, ast.Name) else None


def mutated_roots(statement):
    """Names whose objects a top-level statement changes in place.

    `CACHE["k"] = v`, `config.x = 1`, `del table[k]`, `REGISTRY.update(...)`,
    `items += [x]` on an attribute.  A bare call of a module function is not
    counted: a slice never runs module code nobody asked for.
    """
    s = statement
    targets = []
    if isinstance(s, ast.Assign):
        targets = s.targets
    elif isinstance(s, (ast.AugAssign, ast.AnnAssign)):
        targets = [s.target]
    elif isinstance(s, ast.Delete):
        targets = s.targets
    out = set()
    for target in targets:
        for node in ast.walk(target):
            if isinstance(node, (ast.Attribute, ast.Subscript)):
                name = root_name(node)
                if name:
                    out.add(name)
    if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Attribute):
        name = root_name(s.value.func.value)
        if name:
            out.add(name)
    return out


# Interpreter settings each copy of the code keeps its own of (see runtime._code_set_recursion_limit).  A
# module-level call that changes one changes how all of the program's code runs, whether or not that code
# names the module the setting belongs to, so it is part of the slice of every module that is loaded.
PROCESS_SETTINGS = {"sys": {"setrecursionlimit"}}
# Attributes whose value is a setting of the whole process: a module that sets one when it loads sets it for all
# the program's code, whatever the function under test uses, so the statement is part of every slice of its module.
PROCESS_HOOKS = {"sys": {"unraisablehook"}}


def setting_statements(statements):
    """Indexes of top-level statements (outside definitions) that call one of PROCESS_SETTINGS, through a
    module-level `import sys` (as any name) or `from sys import setrecursionlimit` (as any name), or that set
    one of PROCESS_HOOKS through such an import (`sys.unraisablehook = report`, or the same with setattr)."""
    modules, functions = {}, set()
    for statement in statements:
        if isinstance(statement, ast.Import):
            for alias in statement.names:
                if alias.name in PROCESS_SETTINGS or alias.name in PROCESS_HOOKS:
                    modules[alias.asname or alias.name] = alias.name
        elif isinstance(statement, ast.ImportFrom) and not statement.level and statement.module in PROCESS_SETTINGS:
            for alias in statement.names:
                if alias.name in PROCESS_SETTINGS[statement.module]:
                    functions.add(alias.asname or alias.name)
    if not modules and not functions:
        return []

    def hook(target):   # sys.unraisablehook, through a module-level import of sys
        return (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                and target.attr in PROCESS_HOOKS.get(modules.get(target.value.id), ()))

    def calls(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return False
        if isinstance(node, ast.Call):
            function = node.func
            if (isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name)
                    and function.attr in PROCESS_SETTINGS.get(modules.get(function.value.id), ())):
                return True
            if isinstance(function, ast.Name) and function.id in functions:
                return True
            if (isinstance(function, ast.Name) and function.id == "setattr" and len(node.args) == 3
                    and isinstance(node.args[0], ast.Name) and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value in PROCESS_HOOKS.get(modules.get(node.args[0].id), ())):
                return True
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(hook(t) for t in targets):
                return True
        return any(calls(child) for child in ast.iter_child_nodes(node))

    return [i for i, statement in enumerate(statements) if calls(statement)]


def optional_import_lines(tree):
    """Line numbers of imports guarded by `try: ... except ImportError:`.

    For such an import of a package the checker does not have, the runner raises
    ImportError, so the code takes its own fallback path (often the standard
    library), as it would where the package is not installed.
    """
    lines = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            continue
        caught = set()
        for handler in node.handlers:
            if handler.type is None:
                caught.add("BaseException")
            for element in ([handler.type] if not isinstance(handler.type, ast.Tuple) else handler.type.elts):
                if isinstance(element, ast.Name):
                    caught.add(element.id)
                elif isinstance(element, ast.Attribute):
                    caught.add(element.attr)
        if caught & IMPORT_ERRORS:
            for child in node.body:
                for inner in ast.walk(child):
                    if isinstance(inner, (ast.Import, ast.ImportFrom)):
                        lines.add(inner.lineno)
    return sorted(lines)


def attribute_chains(node, name):
    """Attribute chains read from `name`: `name.a.b(...)` gives ["a", "b"].

    A bare use of the name (passed, returned, iterated) gives [].
    """
    chains = []
    parents = {}
    for parent in ast.walk(node):
        for child in ast.iter_child_nodes(parent):
            parents[id(child)] = parent
    for leaf in ast.walk(node):
        if isinstance(leaf, ast.Name) and leaf.id == name and isinstance(leaf.ctx, ast.Load):
            chain = []
            current = leaf
            while True:
                parent = parents.get(id(current))
                if isinstance(parent, ast.Attribute) and parent.value is current:
                    chain.append(parent.attr)
                    current = parent
                    continue
                break
            chains.append(chain)
    return chains


def strip_docstring(body):
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        return body[1:]
    return body


def normalized_dump(node):
    """AST text for comparing two definitions: docstrings, positions and comments ignored."""
    clone = ast.parse(ast.unparse(node)).body[0]
    for child in ast.walk(clone):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            child.body = strip_docstring(child.body) or [ast.Pass()]
    return ast.dump(clone, annotate_fields=False, include_attributes=False)


def statement_span(statement):
    first = min([statement.lineno] + [d.lineno for d in getattr(statement, "decorator_list", [])])
    return first, statement.end_lineno
