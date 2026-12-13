"""Check a code change: for each changed function, look for an input on which the versions differ."""
import ast
import time

from . import functions, infer, repro, sandbox
from .slicer import Slicer

DEFAULT_BUDGET = {"max_examples": 200, "seconds": 8.0, "call_timeout": 1.0}
REAL_PACKAGES = ()


def decorator_names(node):
    out = set()
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        out.add(target.id if isinstance(target, ast.Name) else getattr(target, "attr", ""))
    return out


def target(world, qualname):
    module, path = world["entry"]["module"], world["entry"]["path"]
    if "." in qualname:
        cls, name = qualname.split(".", 1)
        return {"kind": "method", "module": module, "qualname": qualname, "class": cls, "name": name, "path": path}
    return {"kind": "function", "module": module, "qualname": qualname, "path": path}


def once_lines(node):
    """Lines of a definition that run when it is defined, not on each call: decorators and the signature."""
    first = min([d.lineno for d in node.decorator_list] + [node.lineno])
    return list(range(first, node.body[0].lineno)) if node.body else []


DECLARED = {"hint", "default"}
INFERRED = {"usage", "name"}


def provenance(params, self_spec=None):
    """Where the input types came from: declared (type hints, defaults), inferred (how the
    code uses the parameter, its name) or guessed (nothing known: any value)."""
    sources = [p.get("source", "none") for p in params if p.get("kind") not in ("var_pos", "var_kw")]
    if self_spec:
        sources += [p.get("source", "none") for p in self_spec.get("params", []) if p.get("kind") not in ("var_pos", "var_kw")]
    if any(s not in DECLARED | INFERRED for s in sources):
        return "guessed"
    if any(s in INFERRED for s in sources):
        return "inferred"
    return "declared"


def grade(counterexample, provenance_label):
    """Tier A: the strongest evidence the checker gives.  Tier B: a reproduced difference with a caveat."""
    caveats = []
    if counterexample.get("phase") == "explicit":
        provenance_label = "call site"
    if counterexample.get("reached_missing_code"):
        caveats.append("the run looked at a stand-in for code the checker does not have: " + ", ".join(counterexample["reached_missing_code"][:2]))
    if counterexample.get("input_notes"):
        caveats.append("edge-case input (" + ", ".join(counterexample["input_notes"]) + ")")
    if provenance_label == "guessed":
        caveats.append("the input's types were guessed (no type hints, defaults or telling use)")
    new = counterexample.get("new", {})
    if new.get("kind") == "raise" and new.get("error") == "RecursionError":
        caveats.append("the new version hit the recursion limit")
    return ("A" if not caveats else "B"), caveats, provenance_label


def build_job(old_tree, new_tree, path, change, budget=None, sources=(), real_packages=REAL_PACKAGES):
    """The sandbox job for one changed function, or (None, reason) when it cannot be run."""
    old_q = change["qualname"]
    new_q = change.get("new_qualname") or old_q
    o, n = change["old"], change["new"]
    if isinstance(o, ast.AsyncFunctionDef) or isinstance(n, ast.AsyncFunctionDef):
        return None, "async function (not run)"
    names_o, names_n = decorator_names(o), decorator_names(n)
    if {"property", "cached_property"} & (names_o ^ names_n) or {"staticmethod", "classmethod"} & (names_o ^ names_n):
        return None, "changed between method kinds"
    ok, why = functions.compatible(o, n)
    if not ok:
        return None, f"signature changed: {why}"
    old_slicer = Slicer(old_tree, path).slice(path, [old_q.split(".")[0]])
    new_slicer = Slicer(new_tree, path).slice(path, [new_q.split(".")[0]])
    old_world = old_slicer.world(old_q)
    new_world = new_slicer.world(new_q)
    module_name = old_world["entry"]["module"]
    context = infer.Context(module_name, old_slicer.modules[module_name].tree, old_slicer)
    is_method = "." in old_q
    params = infer.function_params(o, context, method=is_method)
    self_spec = None
    if is_method and not ({"staticmethod", "classmethod"} & names_o):
        cls_name, method = old_q.split(".", 1)
        cls_node = context.classes.get(cls_name)
        if method == "__init__":
            return None, "constructor (checked through the methods that use it)"
        init = infer.constructor_params(cls_node, context) if cls_node is not None else None
        if init is None:
            return None, "cannot construct an instance (constructor inherited from a class the checker does not build)"
        self_spec = {"t": "class", "module": module_name, "qualname": cls_name, "params": init}
    if {"property", "cached_property"} & names_o:
        params = []
    explicit = infer.call_sites(sources, old_q) if not is_method else []
    job = {
        "old": old_world, "new": new_world,
        "target_old": target(old_world, old_q), "target_new": target(new_world, new_q),
        "params": params, "self": self_spec,
        "seeds": infer.seeds(o, n, *slice_statements(old_slicer, module_name), *slice_statements(new_slicer, new_world["entry"]["module"])),
        "explicit": explicit,
        "changed_lines": {"old": change.get("changed_old", []), "new": change.get("changed_new", [])},
        "signature_lines": {"old": once_lines(o), "new": once_lines(n)},
        "budget": dict(DEFAULT_BUDGET, **(budget or {})),
        "real_packages": list(real_packages),
        "hash_seed": 0,
    }
    return job, None


def slice_statements(slicer, module_name):
    """Top-level statements of the entry module that the slice keeps (helpers, constants, tables)."""
    module = slicer.modules.get(module_name)
    if module is None:
        return []
    return [module.statements[i] for i in sorted(slicer.selected.get(module_name, ()))]


def evidence(params):
    sources = sorted({p.get("source", "none") for p in params if p.get("kind") not in ("var_pos", "var_kw")})
    return sources


def check_change(old_tree, new_tree, path, change, budget=None, sources=(), claim="", sandboxed=True,
                 confirm=True, real_packages=REAL_PACKAGES):
    started = time.monotonic()
    base = {"path": path, "qualname": change["qualname"], "new_qualname": change.get("new_qualname"),
            "change": change["status"], "changed_lines": {"old": change.get("changed_old", []), "new": change.get("changed_new", [])}}
    if change.get("via"):
        base["via"] = change["via"]
    try:
        job, reason = build_job(old_tree, new_tree, path, change, budget, sources, real_packages)
    except RecursionError:
        job, reason = None, "slicing recursion limit"
    if job is None:
        return dict(base, status="unknown", reason=reason, seconds=round(time.monotonic() - started, 3))
    job["sandbox"] = sandboxed
    seconds = job["budget"]["seconds"]
    result = sandbox.run_job(job, seconds=seconds * 3 + 40, drop=sandboxed)
    result.update(base)
    result["inputs_from"] = evidence(job["params"])
    result["slice"] = {"old_modules": len(job["old"]["modules"]), "new_modules": len(job["new"]["modules"]),
                       "old_statements": sum(m["statements"] for m in job["old"]["modules"].values()),
                       "new_statements": sum(m["statements"] for m in job["new"]["modules"].values())}
    if result.get("status") == "counterexample" and confirm:
        script = repro.script(job, result, claim)
        runs = [sandbox.run_script(script, seconds=60, hash_seed=seed, drop=sandboxed) for seed in (0, 1)]
        result["repro"] = {
            "script": script,
            "sha256": repro.digest(script),
            "runs": [{k: r.get(k) for k in ("ran", "tier", "class", "reason")} for r in runs],
            "reproduced": all(r.get("ran") and r.get("tier") == "strong" for r in runs),
        }
        if not result["repro"]["reproduced"]:
            result["status"] = "unknown"
            result["reason"] = "counterexample did not reproduce in a fresh process"
    if result.get("status") == "counterexample":
        tier, caveats, label = grade(result["counterexample"], provenance(job["params"], job.get("self")))
        result["tier"] = tier
        result["caveats"] = caveats
        result["counterexample"]["provenance"] = label
    result["seconds"] = round(time.monotonic() - started, 3)
    return result


def check_file(old_tree, new_tree, path, budget=None, sources=(), claim="", sandboxed=True, real_packages=REAL_PACKAGES):
    """Results for every changed definition in one file."""
    old_source, new_source = old_tree.read(path), new_tree.read(path)
    if old_source is None or new_source is None:
        return [{"path": path, "status": "skipped", "reason": "file added or removed"}]
    out = []
    for change in functions.changes(old_source, new_source):
        if change["status"] in ("modified", "renamed", "affected"):
            out.append(check_change(old_tree, new_tree, path, change, budget, sources or (old_source, new_source), claim,
                                    sandboxed, real_packages=real_packages))
        else:
            out.append({"path": path, "qualname": change.get("qualname"), "change": change["status"], "status": "not_compared",
                        "reason": change.get("reason") or change["status"]})
    return out
