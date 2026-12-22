"""Merkle diff -> impacted Python functions -> source-derived Lean obligations.

The first integration supports pure sort/take functions over score/ID posts.
Certificates explicitly retain the trusted AST-lowering assumption and never
declare arbitrary application changes correct.
"""
from __future__ import annotations

import argparse
import ast
import __future__
import copy
import functools
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import statistics
import subprocess
import sys
import time

from . import certify as backend
from .merkle import compare, digest, list_worktrees, python_impact, snapshot_commit, snapshot_worktree
from . import loop_idioms
from .python_subset import (Expr, INPUT, PREFIX, REFERENCE, SORT_PREFIX, SourceView,
                            Unsupported, ast_digest, extract)
from .optimality import certify_optimum


IR_LIBRARY = backend.LEAN_DIR.joinpath("SourceExpr.lean.inc").read_text()

TRUST = [
    "The small Python AST reader/lowerer and Python builtin sort/slice correspondence are trusted, not proved in Lean",
    "Inputs are plain lists of plain score/ID dictionaries or 2-tuples, with integer scores, unique nonnegative integer IDs, and nonnegative integer k",
    "Results are compared as value sequences for two positional arguments; object identity, exceptions outside the domain, module initialization, external callers, and application intent are outside the theorem",
    "Extracted functions execute in an isolated namespace with the captured ranking helper and the unmodified sorting builtin",
    "Optimality is in the stated sort/take grammar and abstract operation model, assuming builtin slices/sorts return fresh lists; CPython cost correspondence is trusted, and the condition-check strategy is not proved optimal",
    "Hashes bind observed content; they do not authenticate a certificate producer or provide an atomic filesystem snapshot"]

TRUST_SLICED = [
    "Sliced mode models only each function's dependency slice. Every module the slice reads from is checked syntactically, in every scope, for rebinding of the names the slice uses, attribute writes that could patch them, and dynamic namespace access; standard-library imports are trusted like CPython, and evaluating annotations is assumed to have no side effects",
    "Sliced mode lists every other statement that runs at import time in those modules as an assumption, with its file and line; that code is not modeled",
    "Sliced mode matches loops and recursion by shape to state-machine models in lean/LoopIdioms.lean; the match is trusted, each model's equality with take is kernel-checked, and every lowering is also run against the original function on exhaustive small inputs. heapq.nsmallest is accepted through its documented contract, listed as an assumption"]


def git(root, *args):
    return subprocess.run(["git","-C",str(root),*args],capture_output=True,check=True).stdout.decode().strip()


def toolkit_hashes():
    base = Path(__file__).parent
    return {name:backend.sha256(base/name) for name in
            ["python_subset.py","verify_change.py","optimality.py","certify.py","merkle.py","loop_idioms.py",
             "lean/TopK.lean","lean/LoopIdioms.lean","lean/SourceExpr.lean.inc","lean/OperationCost.lean.inc","lean/SourceRuntime.lean.inc"]}


def find_lean(explicit=None):
    invocation = explicit or shutil.which("lean")
    adjacent = Path(sys.executable).absolute().with_name("lean")
    if not invocation and adjacent.is_file():
        invocation = str(adjacent)
    return backend.resolve_lean(invocation)


NESTED = "Expressions nested too deeply to analyze"


def functions(view, path):
    return {node.name:node for node in view.module(path).body
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))}


def initialization_digest(view,path):
    nodes = [node for node in view.module(path).body
             if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and not (
                 isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str))]
    return ast_digest(ast.Module(body=nodes,type_ignores=[]))


def infer_shortcut(before, after):
    if before.expression == after.expression:
        return "identity", ()
    if before.expression == REFERENCE and after.expression == PREFIX:
        return "top-k", ("prefixSorted","prefixOutranksTail")
    if before.expression == REFERENCE and after.expression == SORT_PREFIX:
        return "sort-prefix", ("dominates",)
    raise Unsupported(f"No proof rule for {before.expression.display()} -> {after.expression.display()}")


def source_proof(before, after, shortcut, selected, candidate_root):
    if shortcut == "identity":
        findings = {():{"condition":[],"status":"survived_bounded_search"}}
        source = backend.LEAN_DIR.joinpath("TopK.lean").read_text()
        names, all_names = {}, []
        search = {"role":"Syntactically equal source-derived IR; proof by definitional equality"}
    else:
        findings,search = backend.search(shortcut)
        source,names,all_names = backend.proof_source(findings,shortcut)
    model = IR_LIBRARY + f"""
namespace TruthQuotient
def baselineExpr : SourceExpr := {before.expression.lean()}
def candidateExpr : SourceExpr := {after.expression.lean()}
def extractedReference (xs : List Post) (k : Nat) := evalSource baselineExpr xs k
def extractedCandidate (xs : List Post) (k : Nat) := evalSource candidateExpr xs k
def observedCandidateRoot : String := {json.dumps(candidate_root)}
end TruthQuotient
"""
    declarations = []
    for combo,row in findings.items():
        if row["status"] == "unknown":
            continue
        name = "source_" + backend.condition_name(combo)
        if shortcut == "identity":
            declarations.append(f"theorem {name} (xs : List Post) (k : Nat) :\n"
                                "    extractedReference xs k = extractedCandidate xs k := by rfl")
        elif row["status"] == "disproved":
            ex = row["counterexample"]
            posts,k = backend.lean_posts(ex["posts"]),ex["k"]
            declarations.append(f"theorem {name} : ({backend.guard_expr(combo,'('+posts+')',str(k))}) = true ∧\n"
                                f"    extractedReference {posts} {k} ≠ extractedCandidate {posts} {k} := by\n"
                                "  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using "
                                f"{names[combo]}")
        else:
            declarations.append(f"theorem {name} (xs : List Post) (k : Nat)\n"
                                f"    (h : ({backend.guard_expr(combo)}) = true) :\n"
                                "    extractedReference xs k = extractedCandidate xs k := by\n"
                                "  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using "
                                f"({names[combo]} xs k h)")
        row["source_theorem"] = "TruthQuotient."+name
        all_names.append(name)
    selected_name = "source_"+backend.condition_name(selected)
    guard = backend.guard_expr(selected)
    if shortcut == "identity":
        guarded = "by simpa using (source_unconditional xs k).symm"
    else:
        guarded = f"by\n  split\n  · rename_i h\n    exact ({selected_name} xs k h).symm\n  · rfl"
    declarations.append("theorem source_guarded (xs : List Post) (k : Nat) :\n"
                        f"    (if ({guard}) then extractedCandidate xs k else extractedReference xs k) =\n"
                        f"      extractedReference xs k := {guarded}")
    all_names.append("source_guarded")
    source += model + "\nnamespace TruthQuotient\n" + "\n\n".join(declarations) + "\nend TruthQuotient\n"
    source += "\n".join(f"#print axioms TruthQuotient.{name}" for name in all_names
                         if name.startswith("source_"))+"\n"
    return source,model,findings,search,all_names


def wrapper_source(before,after,representation,selected):
    """Emit readable captured source functions and a domain-checking fallback."""
    def nested(source,name):
        module = ast.parse(source)
        definitions = [n for n in module.body if isinstance(n,ast.FunctionDef)]
        function = copy.deepcopy(definitions[-1])
        original = function.name
        function.name = name
        function.body = [*copy.deepcopy(definitions[:-1]),*function.body]
        if any(isinstance(n,ast.Name) and n.id == original for n in ast.walk(definitions[-1])):
            # A self-recursive function calls itself by its source name.
            function.body.insert(0,ast.parse(f"{original} = {name}").body[0])
        return ast.unparse(ast.fix_missing_locations(function))
    key_expr = "(-p['score'], p['id'])" if representation == "mapping" else "(-p[0], p[1])"
    if representation == "mapping":
        shape = "type(p) is dict and set(p) == {'score', 'id'} and type(p['score']) is int and type(p['id']) is int and p['id'] >= 0"
        uid = "p['id']"
    else:
        shape = "type(p) is tuple and len(p) == 2 and type(p[0]) is int and type(p[1]) is int and p[1] >= 0"
        uid = "p[1]"
    return f'''from __future__ import annotations

{nested(before.executable_source,"_reference")}

{nested(after.executable_source,"_candidate")}

def _key(p):
    return {key_expr}

def in_domain(posts, k):
    if type(posts) is not list or type(k) is not int or k < 0:
        return False
    if not all({shape} for p in posts):
        return False
    return len({{{uid} for p in posts}}) == len(posts)

def _ordered(values):
    return all(_key(values[i-1]) <= _key(values[i]) for i in range(1, len(values)))

def _condition_on_validated_inputs(posts, k):
    m = min(k, len(posts))
    for name in {selected!r}:
        if name == "sorted" and not _ordered(posts):
            return False
        if name == "prefixSorted" and not all(_key(posts[i-1]) <= _key(posts[i]) for i in range(1, m)):
            return False
        if name == "prefixOutranksTail" and m and not all(_key(posts[m-1]) <= _key(posts[i]) for i in range(m, len(posts))):
            return False
        if name == "dominates" and m:
            worst = posts[max(range(m), key=lambda i: _key(posts[i]))]
            if not all(_key(worst) <= _key(posts[i]) for i in range(m, len(posts))):
                return False
    return True

def condition(posts, k):
    return in_domain(posts, k) and _condition_on_validated_inputs(posts, k)

def guarded(posts, k):
    if not in_domain(posts, k):
        raise ValueError("Input is outside the certificate domain")
    return _candidate(posts, k) if _condition_on_validated_inputs(posts, k) else _reference(posts, k)
'''


def compile_wrapper(source):
    tree = ast.parse(source)
    tree.body = [node for node in tree.body if not isinstance(node,ast.ImportFrom)]
    namespace = {}
    exec(compile(ast.fix_missing_locations(tree),"<tq-generated-guard>","exec",
                 flags=__future__.annotations.compiler_flag,dont_inherit=True),namespace)
    return namespace


def adapt(posts,representation):
    return [{"score":s,"id":i} for s,i in posts] if representation == "mapping" else list(posts)


def evaluate(expression,posts,k,representation):
    if expression.op == "input":
        return posts
    value = evaluate(expression.child,posts,k,representation)
    if expression.op == "take":
        return value[:k]
    rank = (lambda p:(-p["score"],p["id"])) if representation == "mapping" else backend.key
    return sorted(value,key=rank)


def lean_execution(directory,lean,selected,workload_path,proof_hash):
    proof_bytes = (directory/"Proof.lean").read_bytes()
    if hashlib.sha256(proof_bytes).hexdigest() != proof_hash:
        raise Unsupported("Source proof changed before model execution")
    tail = backend.LEAN_DIR.joinpath("SourceRuntime.lean.inc").read_text()
    guard = backend.guard_expr(selected,"c.posts","c.k")
    (directory/"SourceRuntime.lean").write_text("import Lean\n"+proof_bytes.decode()+tail.replace("__SOURCE_GUARD__",guard))
    result = subprocess.run([lean,"--run","SourceRuntime.lean",str(workload_path)],
                            cwd=directory,capture_output=True,text=True,timeout=120)
    (directory/"lean-execution.log").write_text(result.stdout+result.stderr)
    if result.returncode:
        raise Unsupported("Lean could not execute the exact source-derived models; see lean-execution.log")
    return json.loads(result.stdout.strip().splitlines()[-1])


def time_functions(functions,posts,k,rounds):
    repetitions = max(1,min(50,4000//(len(posts)+1)))
    timings = {name:[] for name in functions}
    sink = sum(len(function(posts,k)) for function in functions.values())
    names = list(functions)
    for round_index in range(rounds):
        offset = round_index%len(names)
        for name in names[offset:]+names[:offset]:
            start = time.perf_counter_ns()
            for _ in range(repetitions):
                sink += len(functions[name](posts,k))
            timings[name].append((time.perf_counter_ns()-start)/repetitions)
    return {"repetitions":repetitions,"ns_per_call":timings,"checksum":sink}


def summarize_timings(rows,rounds):
    buckets = {}
    names = list(rows[0]["ns_per_call"])
    for size in sorted({row["n"] for row in rows}):
        subset = [row for row in rows if row["n"]==size]
        averages = {name:statistics.median([sum(row["ns_per_call"][name][i] for row in subset)/len(subset)
                                           for i in range(rounds)]) for name in names}
        buckets[str(size)] = {"cases":len(subset),"median_ns_per_case":averages,
                              "guarded_speedup":averages["reference"]/averages["guarded"]}
    return buckets


def execute_and_measure(before,after,representation,selected,wrapper,workload,rounds,lean_rows):
    checks = 0
    for values,k in backend.small_inputs(4):
        posts = adapt(values,representation)
        for extracted in [before,after]:
            if extracted.function(posts,k) != evaluate(extracted.expression,posts,k,representation):
                raise Unsupported("Captured Python function disagrees with its extracted IR")
        checks += 1
    rows,coverage = [],0
    for case,lean_row in zip(workload["cases"],lean_rows,strict=True):
        values = [(p["score"],p["id"]) for p in case["posts"]]
        posts,k = adapt(values,representation),case["k"]
        facts = backend.conditions(values,k)
        accepted = wrapper["condition"](posts,k)
        if accepted != all(facts[name] for name in selected):
            raise Unsupported("Generated Python condition disagrees with the formal predicate translation")
        reference = before.function(posts,k)
        actual = after.function(posts,k)
        if (reference != evaluate(before.expression,posts,k,representation) or
                actual != evaluate(after.expression,posts,k,representation) or wrapper["guarded"](posts,k) != reference):
            raise Unsupported("Held-out Python/model/fallback outputs disagree")
        ids = (lambda output:[p["id"] for p in output]) if representation=="mapping" else (lambda output:[p[1] for p in output])
        if ids(reference)!=lean_row["reference_ids"] or ids(actual)!=lean_row["candidate_ids"] or accepted!=lean_row["guard"]:
            raise Unsupported("Actual Python source or guard disagrees with executed Lean models")
        coverage += accepted
        functions = {"reference":before.function,"raw_candidate":after.function,"guarded":wrapper["guarded"]}
        rows.append({"n":len(posts),"k":k,"group":case["group"],"guard_accepts":accepted,
                     "raw_candidate_matches_reference":actual==reference,
                     **time_functions(functions,posts,k,rounds)})
    return {"status":"measured","bounded_source_ir_comparisons":checks,"cases":rows,"by_input_length":summarize_timings(rows,rounds),
            "includes":"Actual isolated Python source, domain validation, condition check, shortcut/fallback, and common output-length consumption",
            "coverage":{"accepted":coverage,"total":len(rows),"fraction":coverage/len(rows)},
            "scope":"Differential execution is validation of the trusted translator, not a proof of Python semantics"}


def merge_assumptions(before, after):
    """One entry per distinct assumption, marked with the side(s) it came from."""
    merged = {}
    for side,items in [("baseline",before.assumptions),("candidate",after.assumptions)]:
        for item in items:
            identity = json.dumps({k:v for k,v in item.items() if k != "names"},sort_keys=True)
            entry = merged.setdefault(identity,{**item,"side":side})
            if entry["side"] != side:
                entry["side"] = "both"
            if "names" in item:
                entry["names"] = sorted(set(entry["names"]) | set(item["names"]))
    return list(merged.values())


@functools.lru_cache(maxsize=None)
def check_idioms(output, lean):
    """Kernel-check the loop/recursion idiom lemmas once per run, on a copy beside the report."""
    directory = Path(output)/"loop-idioms"
    directory.mkdir(parents=True,exist_ok=True)
    copied = directory/loop_idioms.LEAN_FILE
    copied.write_bytes(backend.LEAN_DIR.joinpath(loop_idioms.LEAN_FILE).read_bytes())
    return backend.check_proof(copied,lean,sorted(loop_idioms.LEMMAS.values()))


def verify_function(before_view,after_view,path,name,root,output,lean,workload,rounds):
    row = {"path":path,"function":name,"status":"unknown"}
    directory = output / (digest([path,name])[:12]+"-"+name)
    directory.mkdir(parents=True,exist_ok=True)
    try:
        before,after = extract(before_view,path,name),extract(after_view,path,name)
        if before.mode == "sliced":
            row.update(mode="sliced",assumptions=merge_assumptions(before,after))
            if before.idioms or after.idioms:
                audit = check_idioms(str(output),lean)
                row["idiom_proof"] = audit
                if audit["status"] != "checked":
                    raise Unsupported("Lean did not check the loop/recursion idiom lemmas: "+audit.get("reason",""))
        if before.arguments != after.arguments:
            raise Unsupported("Changed parameter names/signature require a separate API contract")
        if before.representation and after.representation and before.representation != after.representation:
            raise Unsupported("Candidate changes the post representation")
        representation = before.representation or after.representation
        if representation is None:
            raise Unsupported("No rank key establishes the post representation")
        shortcut,selected = infer_shortcut(before,after)
        row.update(shortcut=shortcut,selected_condition=list(selected),representation=representation,
                   baseline=before.manifest(),candidate=after.manifest(),artifact_directory=directory.name)
        source,model,findings,search,names = source_proof(before,after,shortcut,selected,root)
        (directory/"Proof.lean").write_text(source)
        (directory/"Model.lean").write_text("import Std\n"+backend.LEAN_DIR.joinpath("TopK.lean").read_text().removeprefix("import Std\n")+model)
        guard_source = wrapper_source(before,after,representation,selected)
        (directory/"Guard.py").write_text(guard_source)
        audit = backend.check_proof(directory/"Proof.lean",lean,names)
        row.update(proof=audit,search=search,conditions={backend.condition_name(c):r for c,r in findings.items()})
        if audit["status"] != "checked":
            raise Unsupported(audit.get("reason","Lean did not check the source-derived theorem"))
        wrapper = compile_wrapper(guard_source)
        lean_rows = lean_execution(directory,lean,selected,output/"workload.json",audit["file_sha256"])
        measurement = execute_and_measure(before,after,representation,selected,wrapper,workload,rounds,lean_rows)
        (directory/"measurements.json").write_text(json.dumps(measurement,indent=2)+"\n")
        for combo,finding in findings.items():
            if finding["status"] == "survived_bounded_search":
                finding["status"] = "proven_in_extracted_model"
            elif finding["status"] == "disproved":
                finding["counterexample_lean_checked"] = True
        unconditional = findings[()]
        row.update(status="proven_in_extracted_model" if shortcut=="identity" else "conditional_in_extracted_model",
                   unconditional_equivalence="proven_in_extracted_model" if shortcut=="identity" else unconditional["status"],
                   coverage=measurement["coverage"],runtime=measurement["by_input_length"],
                   differential_checks=measurement["bounded_source_ir_comparisons"],
                   artifacts={p.name:backend.sha256(p) for p in directory.iterdir() if p.is_file()})
        row["optimality"] = certify_optimum(before,after,root,directory,lean,workload,representation,rounds)
        if before.mode == "sliced" and (before.idioms or after.idioms or row.get("assumptions")) and \
                row["optimality"].get("status") == "unknown" and not before.cost_faithful:
            row["optimality"]["reason"] = "The cost model has no rule for loops, recursion, or heap selection"
        # Keep exact input bytes alongside the certificate, including helpers.
        for view,label,extracted in [(before_view,"baseline",before),(after_view,"candidate",after)]:
            for dependency in extracted.dependencies:
                destination = directory/"sources"/label/dependency
                destination.parent.mkdir(parents=True,exist_ok=True)
                destination.write_bytes(view.read(dependency))
        row["artifact_hashes"] = {p.relative_to(output).as_posix():backend.sha256(p)
                                  for p in directory.rglob("*") if p.is_file()}
    except (Unsupported,SyntaxError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as exc:
        row.update(status="unknown",reason=str(exc))
    except RecursionError:
        row.update(status="unknown",reason=NESTED)
    return row


def check_certificate(path,worktree):
    certificate = json.loads(path.read_text())
    root = Path(git(worktree or certificate["worktree"],"rev-parse","--show-toplevel"))
    observed = snapshot_worktree(root,tuple(certificate["exclusions"]))
    reasons = []
    if observed.root != certificate["candidate_root"] or observed.unknown != certificate["candidate_unknown"]:
        reasons.append("worktree input tree changed")
    if toolkit_hashes() != certificate["toolkit_hashes"]:
        reasons.append("translator, verifier, or proof library changed")
    for relative,expected in certificate["artifact_hashes"].items():
        target = path.parent/relative
        if not target.is_file() or backend.sha256(target) != expected:
            reasons.append("certificate artifact changed: "+relative)
    return {"status":"stale" if reasons else "current","reasons":reasons,
            "certificate_status":certificate["status"],"candidate_root":observed.root,
            "all_selected_candidates_have_optimality_proofs":certificate.get("all_selected_candidates_have_optimality_proofs",False),
            "interpretation":"Freshness only, relative to a trusted manifest; no authenticity or whole-application correctness claim"}


def verify(args):
    if args.check:
        result = check_certificate(args.check.resolve(),args.worktree)
        print(json.dumps(result,indent=2))
        accepted = result["status"]=="current" and result["certificate_status"] in {"conditional","proven_in_extracted_model"}
        if getattr(args,"require_optimality",False):
            accepted = accepted and result["all_selected_candidates_have_optimality_proofs"]
        return 0 if accepted else 2
    root = Path(git(args.worktree or Path.cwd(),"rev-parse","--show-toplevel")).resolve()
    commit = git(root,"rev-parse","--verify","--end-of-options",args.base+"^{commit}")
    output = args.output.resolve()
    if output == root or root.is_relative_to(output):
        raise ValueError("Output must not contain the worktree")
    exclusions = (".pytest_cache",)
    if output.is_relative_to(root):
        excluded = output.relative_to(root).as_posix()
        tracked = git(root,"ls-files","--",excluded)
        if tracked:
            raise ValueError("Output directory overlaps tracked inputs")
        exclusions += (excluded,)
    baseline = snapshot_commit(root,commit,exclusions)
    observed = snapshot_worktree(root,exclusions)
    changes = compare(baseline,observed)
    changed = sorted(set().union(*map(set,changes.values())))
    impact = python_impact(root,observed,changed)
    sliced = bool(getattr(args,"sliced",False))
    before_view,after_view = SourceView(root,baseline,commit,sliced=sliced),SourceView(root,observed,sliced=sliced)
    candidates = sorted(set(impact["possibly_affected_python_paths"]) | {p for p in changed if p.endswith(".py")})
    all_candidates = list(candidates)
    if args.file:
        selected = {PurePosixPath(p).as_posix() for p in args.file}
        if any(p not in candidates for p in selected):
            raise ValueError("Selected files must be changed or affected by a changed dependency")
        candidates = [p for p in candidates if p in selected]
    output.mkdir(parents=True,exist_ok=True)
    workload = backend.validate_workload(json.loads(args.workload.read_text()) if args.workload else backend.generated_workload())
    if any(set(post)!={"score","id"} for row in workload["cases"] for post in row["posts"]):
        raise ValueError("Source certification currently requires exact score/ID records")
    (output/"workload.json").write_text(json.dumps(workload,separators=(",",":"))+"\n")
    hashes = toolkit_hashes()
    lean = find_lean(args.lean)
    rows = []
    for path in candidates:
        try:
            old = functions(before_view,path) if path in baseline.files else {}
            new = functions(after_view,path) if path in observed.files else {}
            initialization_changed = (path in baseline.files and path in observed.files and
                    initialization_digest(before_view,path)!=initialization_digest(after_view,path))
            initialization_row = {"path":path,"scope":"module_initialization","status":"unknown",
                                  "reason":"Changed imports or module-level behavior require a separate initialization contract"}
            if initialization_changed and not sliced:
                rows.append(initialization_row)
            first_row = len(rows)
            if not old and not new:
                rows.append({"path":path,"status":"unknown","reason":"Module/class change has no supported paired function contract"})
            for name in sorted(set(old)|set(new)):
                if args.function and name not in args.function:
                    continue
                try:
                    direct = name not in old or name not in new or ast_digest(old[name]) != ast_digest(new[name])
                except RecursionError:   # whether it changed is unknown
                    rows.append({"path":path,"function":name,"status":"unknown","reason":NESTED})
                    continue
                dependency_change = path not in changed or bool(impact["literal_import_dependencies"].get(path))
                if not direct and not dependency_change:
                    continue
                if name not in old or name not in new:
                    rows.append({"path":path,"function":name,"status":"unknown","reason":"Added or removed function has no paired equivalence contract"})
                    continue
                rows.append(verify_function(before_view,after_view,path,name,observed.root,output,lean,workload,args.rounds))
            if initialization_changed and sliced:
                # A function claim can carry the changed initialization as a stated
                # assumption; with no such claim the change stays unknown.
                claimed = [row for row in rows[first_row:] if row.get("function") and row["status"] != "unknown"]
                for row in claimed:
                    row.setdefault("assumptions",[]).append({
                        "kind":"changed_module_initialization","path":path,"side":"candidate",
                        "assumes":"Module-level code changed between baseline and candidate; it is not modeled and is assumed not to rebind or patch the modeled names"})
                if not claimed:
                    rows.append(initialization_row)
        except (Unsupported,SyntaxError,ValueError) as exc:
            rows.append({"path":path,"status":"unknown","reason":str(exc)})
        except RecursionError:
            rows.append({"path":path,"status":"unknown","reason":NESTED})
    repeated = snapshot_worktree(root,exclusions)
    stable = observed.root==repeated.root and observed.unknown==repeated.unknown and hashes==toolkit_hashes()
    if not stable:
        for row in rows:
            row.update(status="unknown",reason="Worktree or verifier changed during analysis")
            if row.get("optimality"):
                row["optimality"].update(status="unknown",proposed_change_status="unknown",
                                         reason="Worktree or verifier changed during analysis")
    known = [row for row in rows if row["status"] != "unknown"]
    unknown = [row for row in rows if row["status"] == "unknown"]
    status = "partial" if known and unknown else ("conditional" if known else "unknown")
    if known and not unknown and all(row["status"]=="proven_in_extracted_model" for row in known):
        status = "proven_in_extracted_model"
    assumptions = [{"function":f"{row['path']}:{row['function']}",**item} for row in known for item in row.get("assumptions",[])]
    if status == "proven_in_extracted_model" and assumptions:
        status = "conditional"   # proved in the model, assuming the listed unmodeled code
    optimum = [row for row in known if row.get("optimality",{}).get("status")=="proven_in_cost_model"]
    all_minimal = bool(known) and not unknown and all(
        row.get("optimality",{}).get("proposed_change_status")=="proven_in_cost_model" for row in known)
    report = {"schema":"tq-source-change-v2","status":status,"worktree":str(root),"base_commit":commit,
              "baseline_root":baseline.root,"candidate_root":observed.root,"candidate_unknown":observed.unknown,
              "exclusions":exclusions,"worktree_registry":list_worktrees(root),"changes":changes,
              "python_import_impact":impact,"functions":rows,"toolkit_hashes":hashes,
              "workload_sha256":backend.sha256(output/"workload.json"),"trust_assumptions":TRUST+(TRUST_SLICED if sliced else []),
              "mode":"sliced" if sliced else "strict","assumption_free":not assumptions,"assumptions":assumptions,
              "whole_application_verified":False,"all_selected_functions_have_model_proofs":bool(known) and not unknown,
              "all_selected_candidates_have_optimality_proofs":all_minimal,
              "optimality_summary":{"synthesized_minima":len(optimum),
                  "supplied_candidates_proved_minimal":sum(row["optimality"]["proposed_change_status"]=="proven_in_cost_model" for row in optimum),
                  "scope":"Conditional minimum operation count in the declared grammar/cost model; neither global guard-strategy nor wall-clock optimality"},
              "unguarded_replacement":"disproved" if any(row.get("unconditional_equivalence")=="disproved" for row in known)
                  else ("proven_in_extracted_model" if known and not unknown and status=="proven_in_extracted_model" else "unknown"),
              "selection":{"files":candidates,"functions":args.function or "all paired top-level functions",
                           "unselected_impacted_files":sorted(set(all_candidates)-set(candidates))},
              "unmodeled_changed_paths":[p for p in changed if not p.endswith(".py")],
              "consistency":"Two matching observed snapshots, not an atomic filesystem snapshot",
              "review_practices":{"source":"https://www.greptile.com/blog/how-to-build-a-code-review-agent",
                                  "applied":["Trace imported rank helpers beyond changed lines","Retain source-linked counterexamples",
                                             "Execute validated source and guard/fallback","Record unknown coverage and proof boundaries"]}}
    (output/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    artifacts = {p.relative_to(output).as_posix():backend.sha256(p) for p in output.rglob("*")
                 if p.is_file() and p.name not in {"certificate.json","report.txt"}}
    certificate = {key:report[key] for key in ["schema","status","worktree","base_commit","baseline_root",
                   "candidate_root","candidate_unknown","exclusions","toolkit_hashes"]}
    certificate.update(artifact_hashes=artifacts,trust_assumptions=report["trust_assumptions"],
                       all_selected_candidates_have_optimality_proofs=all_minimal)
    if sliced:
        certificate.update(mode="sliced",assumption_free=not assumptions,assumptions=assumptions)
    (output/"certificate.json").write_text(json.dumps(certificate,indent=2)+"\n")
    readable = [f"Source-change verification: {status}",f"Base: {commit}",f"Candidate Merkle root: {observed.root}",""]
    readable.append("Unguarded replacement: "+report["unguarded_replacement"])
    for row in rows:
        readable.append(f"{row['path']}:{row.get('function','<module>')}: {row['status']}")
        if row.get("reason"):
            readable.append("  "+row["reason"])
        for idiom in [*row.get("baseline",{}).get("idioms",[]),*row.get("candidate",{}).get("idioms",[])]:
            readable.append(f"  Idiom {idiom['idiom']} at lines {idiom['lines'][0]}-{idiom['lines'][1]}: {idiom['lean_lemma']}")
        if row.get("assumptions"):
            readable.append("  Assumes (not modeled):")
            for item in row["assumptions"]:
                where = f"{item['path']}:{item['line']} " if "line" in item else ""
                readable.append(f"    {where}{item.get('statement') or item['kind']} [{item['side']}]")
        if row.get("coverage"):
            readable.append(f"  Guard {row['selected_condition']}: {row['coverage']['accepted']}/{row['coverage']['total']} workload cases")
            readable.append("  Unconditional replacement: "+row["unconditional_equivalence"])
        if row.get("optimality"):
            optimality = row["optimality"]
            readable.append("  Synthesized operation minimum: "+optimality["status"])
            readable.append("  Supplied candidate operation minimum: "+optimality["proposed_change_status"])
            if optimality.get("coverage"):
                readable.append(f"  Optimality under B: {optimality['coverage']['accepted']}/{optimality['coverage']['total']} workload cases; body cost = lower bound = min(k,n)")
            readable.append("  Guard strategy and wall-clock optimality: unknown")
    readable += ["","Whole application verified: false","Trusted boundaries:",*report["trust_assumptions"]]
    (output/"report.txt").write_text("\n".join(readable)+"\n")
    print(json.dumps({"status":status,"mode":report["mode"],"assumptions":len(assumptions),
                      "model_certified_functions":len(known),"unknown_functions":len(unknown),
                      "unguarded_replacement":report["unguarded_replacement"],
                      "optimality":report["optimality_summary"],
                      "whole_application_verified":False,"report":str(output/"report.json")},indent=2))
    accepted = bool(known) and not unknown
    if getattr(args,"require_optimality",False):
        accepted = accepted and all_minimal
    return 0 if accepted else 2


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq verify-change")
    parser.add_argument("--base",default="HEAD")
    parser.add_argument("--worktree",type=Path)
    parser.add_argument("--file",action="append",help="Repository-relative changed/affected Python file")
    parser.add_argument("--function",action="append")
    parser.add_argument("--output",type=Path,default=Path("data/cache/verify-change/latest"))
    parser.add_argument("--workload",type=Path)
    parser.add_argument("--lean")
    parser.add_argument("--rounds",type=int,choices=range(1,11),default=3)
    parser.add_argument("--check",type=Path,help="Check an existing certificate's freshness")
    parser.add_argument("--sliced",action="store_true",
                        help="Model only each function's dependency slice and lower Lean-proved loop/recursion idioms; "
                             "unmodeled import-time code is listed as assumptions instead of making the function unknown")
    parser.add_argument("--require-optimality",action="store_true",
                        help="Exit 2 unless every selected supplied candidate has a checked conditional minimum-operation proof")
    args = parser.parse_args(argv)
    try:
        return verify(args)
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        print(f"tq verify-change: {exc}",file=sys.stderr)
        return 2
