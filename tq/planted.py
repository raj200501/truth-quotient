"""Planted single-point bugs, and rewrites that keep behavior, for measuring a checker on code whose answer is known.

Used by the standard-library validation (research/studies/claim_check/validate_stdlib.py) and by tq self-check.
Nothing here comes from the checker itself.
"""
import ast
import copy


# -- editing one node in place ----------------------------------------------------------

def offsets(source):
    starts = [0]
    for line in source.splitlines(keepends=True):
        starts.append(starts[-1] + len(line.encode("utf-8")))
    return starts


def replace(source, node, text):
    data = source.encode("utf-8")
    starts = offsets(source)
    a = starts[node.lineno - 1] + node.col_offset
    b = starts[node.end_lineno - 1] + node.end_col_offset
    return (data[:a] + text.encode("utf-8") + data[b:]).decode("utf-8")


SWAP_CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
            ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
SWAP_BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult, ast.Div: ast.Mult,
            ast.Mod: ast.FloorDiv, ast.BitAnd: ast.BitOr, ast.BitOr: ast.BitAnd, ast.LShift: ast.RShift, ast.RShift: ast.LShift}


def mutation_sites(function):
    """(operator, node, replacement text) for every single-point mutation in a function body."""
    sites = []
    for node in ast.walk(function):
        if node is function:
            continue
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in SWAP_CMP:
            new = copy.deepcopy(node)
            new.ops = [SWAP_CMP[type(node.ops[0])]()]
            sites.append(("comparison", node, ast.unparse(new)))
        elif isinstance(node, ast.BinOp) and type(node.op) in SWAP_BIN:
            new = copy.deepcopy(node)
            new.op = SWAP_BIN[type(node.op)]()
            sites.append(("arithmetic", node, f"({ast.unparse(new)})"))
        elif isinstance(node, ast.BoolOp):
            new = copy.deepcopy(node)
            new.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            sites.append(("boolean", node, f"({ast.unparse(new)})"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            sites.append(("constant", node, repr(not node.value)))
        elif isinstance(node, ast.Constant) and isinstance(node.value, int) and abs(node.value) < 10 ** 6:
            sites.append(("constant", node, repr(node.value + 1)))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            sites.append(("negation", node, f"({ast.unparse(node.operand)})"))
        elif isinstance(node, (ast.If, ast.While)) and not isinstance(node.test, ast.Constant):
            sites.append(("condition", node.test, f"(not ({ast.unparse(node.test)}))"))
    for parent in ast.walk(function):
        for field in ("body", "orelse"):
            body = getattr(parent, field, None)
            if not isinstance(body, list) or len(body) < 2:
                continue
            for statement in body[:-1]:
                if isinstance(statement, (ast.Assign, ast.AugAssign, ast.Expr)) and not (
                        isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant)):
                    sites.append(("deletion", statement, "pass"))
    return sites


# -- behavior-preserving rewrites ------------------------------------------------------------

def function_text(function):
    return ast.unparse(function)


def rename_locals(function):
    params = {a.arg for a in ast.walk(function.args) if isinstance(a, ast.arg)}
    declared = {n for s in ast.walk(function) if isinstance(s, (ast.Global, ast.Nonlocal)) for n in s.names}
    nested = {id(n) for d in ast.walk(function) if d is not function and isinstance(d, (ast.FunctionDef, ast.Lambda, ast.ClassDef))
              for n in ast.walk(d)}
    stored = {n.id for n in ast.walk(function) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and id(n) not in nested}
    rename = {name: f"{name}_v2" for name in stored - params - declared}
    if not rename:
        return None
    new = copy.deepcopy(function)
    for node in ast.walk(new):
        if isinstance(node, ast.Name) and node.id in rename:
            node.id = rename[node.id]
    return new


def return_through_variable(function):
    new = copy.deepcopy(function)
    for parent in ast.walk(new):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(parent, field, None)
            if not isinstance(body, list):
                continue
            for i, statement in enumerate(body):
                if isinstance(statement, ast.Return) and statement.value is not None:
                    body[i:i + 1] = [ast.Assign(targets=[ast.Name(id="_result_v2", ctx=ast.Store())], value=statement.value, lineno=0),
                                     ast.Return(value=ast.Name(id="_result_v2", ctx=ast.Load()))]
                    return ast.fix_missing_locations(new)
    return None


def dead_branch(function):
    new = copy.deepcopy(function)
    position = 1 if (new.body and isinstance(new.body[0], ast.Expr) and isinstance(new.body[0].value, ast.Constant)) else 0
    new.body.insert(position, ast.If(test=ast.Constant(value=False), body=[ast.Return(value=ast.Constant(value=None))], orelse=[]))
    return ast.fix_missing_locations(new)


def conditional_expression(function):
    new = copy.deepcopy(function)
    for parent in ast.walk(new):
        for field in ("body", "orelse"):
            body = getattr(parent, field, None)
            if not isinstance(body, list):
                continue
            for i, statement in enumerate(body):
                if (isinstance(statement, ast.If) and len(statement.body) == 1 and len(statement.orelse) == 1
                        and isinstance(statement.body[0], ast.Return) and isinstance(statement.orelse[0], ast.Return)
                        and statement.body[0].value is not None and statement.orelse[0].value is not None):
                    body[i] = ast.Return(value=ast.IfExp(test=statement.test, body=statement.body[0].value, orelse=statement.orelse[0].value))
                    return ast.fix_missing_locations(new)
    return None


CONTROLS = {"reformat": lambda f: copy.deepcopy(f), "rename_locals": rename_locals, "return_variable": return_through_variable,
            "dead_branch": dead_branch, "conditional_expression": conditional_expression}


def replace_function(source, function, new_function):
    lines = source.splitlines(keepends=True)
    first = min([function.lineno] + [d.lineno for d in function.decorator_list])
    text = ast.unparse(new_function) + "\n"
    return "".join(lines[:first - 1]) + text + "".join(lines[function.end_lineno:])


def find(tree, name):
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    return None
