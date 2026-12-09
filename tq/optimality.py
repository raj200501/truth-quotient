"""Synthesize a fresh-list shortcut and prove a minimum in an explicit grammar.

Enumeration proposes programs; only a kernel-checked universal lower bound
licenses the word optimal. The source translator and cost correspondence remain
trusted. Internal sorting work is universally quantified, never timed into a proof.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import certify as backend
from .merkle import snapshot_paths
from .python_subset import Expr, INPUT, PREFIX, REFERENCE, SourceView, Unsupported, extract

B = ("prefixSorted", "prefixOutranksTail")
GRAMMAR = "e ::= input | sort(e) | take(e, k); arbitrary finite nesting; fresh outer list required"
COST_MODEL = {
    "name": "list-slot-writes-and-ranking-v1",
    "units": "One output-list slot write or one rank-key evaluation; sort internal work is additional nonnegative units",
    "input": "0 (aliases input, so ineligible as a fresh result)",
    "take(e,k)": "cost(e) + min(k, len(eval(e)))",
    "sort(e)": "cost(e) + 2*len(eval(e)) + S(eval(e))",
    "sort_work": "S is any nonnegative function, covering rank comparisons and additional internal moves; the theorem holds for every S",
    "excluded": ["CPU instructions and wall-clock time", "List header allocation and constant control/index/binding overhead"],
    "correspondence": "Trusted abstract cost interpretation of builtin sorted and slicing; not a formal CPython cost semantics",
}


def expressions(depth):
    """Enumerate each unary expression once, in increasing operation depth."""
    layer = [INPUT]
    yield INPUT
    for _ in range(depth):
        layer = [Expr(op, child) for child in layer for op in ("take", "sort")]
        yield from layer


def eval_expr(expr, posts, k):
    if expr.op == "input":
        return posts
    child = eval_expr(expr.child, posts, k)
    return child[:k] if expr.op == "take" else sorted(child, key=backend.key)


def modeled_cost(expr, posts, k, sort_work=lambda _: 0):
    if expr.op == "input":
        return 0
    value = eval_expr(expr.child, posts, k)
    cost = modeled_cost(expr.child, posts, k, sort_work)
    return cost + (min(k, len(value)) if expr.op == "take" else 2*len(value)+sort_work(value))


def synthesize():
    """Small-input falsification selects a proposal, never establishes a minimum."""
    candidates = list(expressions(3))
    rejected = {INPUT: {"reason": "Input alias violates the fresh-list contract"}}
    accepted_inputs = 0
    for posts, k in backend.small_inputs(3):
        facts = backend.conditions(posts, k)
        if not all(facts[name] for name in B):
            continue
        accepted_inputs += 1
        expected = eval_expr(REFERENCE, posts, k)
        for expr in candidates:
            if expr not in rejected and eval_expr(expr, posts, k) != expected:
                rejected[expr] = {"counterexample": {"posts": posts, "k": k}}
    survivors = [expr for expr in candidates if expr not in rejected]
    # The reusable lower-bound rule closes a take(input) proposal. Other
    # survivors remain unproved; finite search cannot establish optimality.
    selected = next((expr for expr in survivors if expr == PREFIX), None)
    if selected is None:
        raise Unsupported("No surviving proposal matches the available lower-bound rule")
    return selected, {
        "proposal_depth": 3, "proposals": len(candidates), "guarded_small_inputs": accepted_inputs,
        "selected": selected.to_dict(),
        "outcomes": [{"expression": expr.display(), **rejected.get(expr, {"status": "survived_bounded_search"})}
                     for expr in candidates],
        "proof_scope": "All finite expressions, not just the enumerated proposals",
    }


def python_source(expr, representation):
    key = "lambda p: (-p['score'], p['id'])" if representation == "mapping" else "lambda p: (-p[0], p[1])"
    def emit(e):
        if e.op == "input":
            return "posts"
        child = emit(e.child)
        return f"({child})[:k]" if e.op == "take" else f"sorted({child}, key={key})"
    return ('"""Requires the validated input domain and condition B; returns a fresh outer list."""\n'
            f"def optimized(posts, k):\n    return {emit(expr)}\n")


def proof_source(before, optimized, root):
    source = "\n".join(backend.LEAN_DIR.joinpath(name).read_text() for name in
                       ["TopK.lean", "SourceExpr.lean.inc", "OperationCost.lean.inc"])
    equivalence = backend.render_theorem(B, "top-k", "optimal_partition_equivalence")
    source += f'''
namespace TruthQuotient
{equivalence}

def optimalReference : SourceExpr := {before.expression.lean()}
def optimizedExpr : SourceExpr := {optimized.expression.lean()}
def optimalObservedRoot : String := {json.dumps(root)}

theorem optimized_fresh : freshResult optimizedExpr := by trivial

theorem optimized_equivalent (xs : List Post) (k : Nat) (h : guardB xs k = true) :
    evalSource optimizedExpr xs k = evalSource optimalReference xs k := by
  simpa only [optimizedExpr, optimalReference, evalSource] using
    (optimal_partition_equivalence xs k h).symm

theorem optimized_exact_cost (S : List Post → Nat) (xs : List Post) (k : Nat) :
    operationCost S optimizedExpr xs k = min k xs.length := prefix_cost S xs k

theorem optimized_minimum (S : List Post → Nat) (xs : List Post) (k : Nat)
    (h : guardB xs k = true) (other : SourceExpr) (hf : freshResult other)
    (he : evalSource other xs k = evalSource optimalReference xs k) :
    operationCost S optimizedExpr xs k ≤ operationCost S other xs k := by
  apply prefix_minimum S other xs k hf
  exact he.trans (optimized_equivalent xs k h).symm

theorem optimized_guarded_equivalent (xs : List Post) (k : Nat) :
    (if guardB xs k then evalSource optimizedExpr xs k
     else evalSource optimalReference xs k) = evalSource optimalReference xs k := by
  split
  · rename_i h
    exact optimized_equivalent xs k h
  · rfl

theorem optimized_fixed_policy_minimum (S : List Post → Nat) (G : Nat)
    (xs : List Post) (k : Nat) (other : SourceExpr) (hf : freshResult other)
    (he : guardB xs k = true → evalSource other xs k = evalSource optimalReference xs k) :
    policyCost S G (guardB xs k) optimizedExpr optimalReference xs k ≤
      policyCost S G (guardB xs k) other optimalReference xs k := by
  apply prefix_policy_minimum S G (guardB xs k) other optimalReference xs k hf
  intro h
  exact (he h).trans (optimized_equivalent xs k h).symm
end TruthQuotient
'''
    names = ["fresh_output_lower_bound", "prefix_minimum", "optimized_fresh", "optimized_equivalent",
             "optimized_exact_cost", "optimized_minimum", "optimized_guarded_equivalent",
             "optimized_fixed_policy_minimum"]
    source += "\n".join(f"#print axioms TruthQuotient.{name}" for name in names)+"\n"
    return source, names


def certify_optimum(before, after, root, directory: Path, lean, workload, representation, rounds=3):
    result = {"status": "unknown", "proposed_change_status": "unknown",
              "grammar": GRAMMAR, "cost_model": COST_MODEL,
              "precondition": list(B), "fresh_outer_list_required": True,
              "guard_scope": "Body minimum under B; policy minimum only among bodies using the same guard, validation, and reference fallback",
              "global_guard_strategy_optimality": "unknown", "wall_clock_optimality": "unknown"}
    if before.expression != REFERENCE:
        return {**result, "reason": "No synthesis/equivalence rule for this reference expression"}
    if not before.cost_faithful:
        return {**result, "reason": "Reference value IR omits executed work in unused assignments"}
    proposal, search = synthesize()
    result["search"] = search
    destination = directory/"optimization"
    destination.mkdir(exist_ok=True)
    (destination/"Optimized.py").write_text(python_source(proposal, representation))
    # Reparse the emitted bytes. The Lean definition is generated from this
    # extraction, not from an unattached proposed expression.
    emitted = extract(SourceView(destination, snapshot_paths(destination, ["Optimized.py"])), "Optimized.py", "optimized")
    if emitted.expression != proposal or not emitted.cost_faithful:
        raise Unsupported("Emitted optimizer output does not match its costed expression")
    result["generated_source"] = emitted.manifest()
    source, names = proof_source(before, emitted, root)
    (destination/"Optimality.lean").write_text(source)
    audit = backend.check_proof(destination/"Optimality.lean", lean, names)
    result["proof"] = audit
    if audit["status"] != "checked":
        return {**result, "reason": audit.get("reason", "Optimality proof rejected")}
    # Imports remain local to avoid coupling the proof library to the driver.
    from .verify_change import adapt, compile_wrapper, wrapper_source, time_functions, summarize_timings
    guarded = wrapper_source(before, emitted, representation, B)
    (destination/"Guarded.py").write_text(guarded)
    wrapper = compile_wrapper(guarded)
    rows = []
    sorted_cases = 0
    for case in workload["cases"]:
        values = [(p["score"], p["id"]) for p in case["posts"]]
        posts, k = adapt(values, representation), case["k"]
        accepts = wrapper["condition"](posts, k)
        facts = backend.conditions(values, k)
        expected = all(facts[name] for name in B)
        sorted_cases += facts["sorted"]
        actual = emitted.function(posts, k)
        guarded_actual = wrapper["guarded"](posts, k)
        if (accepts != expected or actual is posts or guarded_actual is posts or
                guarded_actual != before.function(posts, k) or
                (accepts and actual != before.function(posts, k))):
            raise Unsupported("Generated optimizer source/guard failed correspondence validation")
        m = min(k, len(posts))
        measured = time_functions({"reference":before.function,"raw_candidate":emitted.function,
                                   "guarded":wrapper["guarded"]},posts,k,rounds)
        rows.append({"n": len(posts), "k": k, "guard_accepts": accepts,
                     "optimality": "proven_in_cost_model" if accepts else "unknown",
                     "body_cost": m, "eligible_lower_bound": m if accepts else None,
                     "optimality_gap": 0 if accepts else None,
                     "guarded_cost": f"G + {m}" if accepts else f"G + cost(reference, n={len(posts)}, k={k})",
                     **measured})
    accepted = sum(row["guard_accepts"] for row in rows)
    result.update(status="proven_in_cost_model", synthesized_expression=proposal.to_dict(),
                  body_cost="min(k,n)", lower_bound="min(k,n)", optimality_gap=0,
                  coverage={"accepted": accepted, "total": len(rows), "fraction": accepted/len(rows)},
                  condition_comparison={"A_sorted":sorted_cases,"B_prefix_and_boundary":accepted,
                                        "total":len(rows),"additional_cases_under_B":accepted-sorted_cases},
                  runtime={"status":"measured","by_input_length":summarize_timings(rows,rounds),
                           "includes":"Generated Python guarded function: domain validation, condition check, synthesized body or reference fallback, and common output-length consumption",
                           "raw_candidate":"The synthesized Optimized.py body; correctness requires B",
                           "role":"Timing is separate evidence, not a proof of optimality"},
                  guard_cost="G is arbitrary and included on both sides of the fixed-policy theorem; it includes validation and condition checking, is not assumed zero, and is not proved minimal",
                  artifacts="optimization/Optimized.py, optimization/Guarded.py, optimization/Optimality.lean",
                  proposed_change_status="proven_in_cost_model" if after.expression == proposal and after.cost_faithful else "unknown")
    if result["proposed_change_status"] == "unknown":
        result["proposed_change_reason"] = ("Value IR omits executed work in unused assignments" if not after.cost_faithful
                                            else "The supplied candidate is not the synthesized minimum; no lower-bound certificate for its selected condition")
    (destination/"costs.json").write_text(json.dumps(rows, indent=2)+"\n")
    return result
