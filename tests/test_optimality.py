"""Regressions at the source/cost/proof boundary, not just value equivalence."""
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tq import certify as backend
from tq.merkle import snapshot_paths
from tq.optimality import B, certify_optimum, eval_expr, expressions, modeled_cost, proof_source, python_source, synthesize
from tq.python_subset import INPUT, PREFIX, REFERENCE, SourceView, extract
from tq.verify_change import compile_wrapper, find_lean, wrapper_source


def extracted(tmp_path, source):
    (tmp_path/"posts.py").write_text(source)
    return extract(SourceView(tmp_path,snapshot_paths(tmp_path,["posts.py"])),"posts.py","top_posts")


@pytest.mark.parametrize("body,faithful",[
    ("a = sorted(posts, key=lambda p: (-p['score'],p['id']))\n    return a[:k]", True),
    ("a = posts[:k]\n    b = a\n    return b", True),
    ("a = sorted(posts, key=lambda p: (-p['score'],p['id']))\n    return posts[:k]", False),
    ("a = posts[:k]\n    a = posts[:k]\n    return a", False),
    ("a = posts[:k]\n    b = a[:k]\n    return a", False),
])
def test_cost_lowering_does_not_hide_executed_dead_work(tmp_path,body,faithful):
    result = extracted(tmp_path,"def top_posts(posts,k):\n    "+body+"\n")
    assert result.cost_faithful is faithful


def test_synthesis_rejects_zero_cost_alias_and_proposes_fresh_slice():
    proposal,search = synthesize()
    assert proposal == PREFIX
    assert search["proposals"] == 15
    assert "alias" in search["outcomes"][0]["reason"]
    assert search["proof_scope"] == "All finite expressions, not just the enumerated proposals"


def test_dead_sort_cannot_borrow_the_slices_minimum_certificate(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN for source cost certificate")
    sort = "sorted(posts,key=lambda p: (-p['score'],p['id']))"
    before = extracted(tmp_path,f"def top_posts(posts,k):\n    return {sort}[:k]\n")
    after = extracted(tmp_path,f"def top_posts(posts,k):\n    unused = {sort}\n    return posts[:k]\n")
    workload = {"cases":[{"posts":[{"score":10,"id":0}],"k":1}]}
    result = certify_optimum(before,after,"fixture",tmp_path,lean,workload,"mapping")
    assert result["status"] == "proven_in_cost_model", result
    assert result["proposed_change_status"] == "unknown"
    assert "unused assignments" in result["proposed_change_reason"]


def test_operation_bound_with_zero_and_nonzero_sort_work_in_deeper_grammar():
    for posts,k in backend.small_inputs(2):
        facts = backend.conditions(posts,k)
        if not all(facts[name] for name in B):
            continue
        reference = eval_expr(REFERENCE,posts,k)
        for expr in expressions(6):
            if expr == INPUT or eval_expr(expr,posts,k) != reference:
                continue
            for work in (lambda xs: 0, lambda xs: len(xs)**2):
                assert modeled_cost(PREFIX,posts,k,work) == min(k,len(posts))
                assert modeled_cost(expr,posts,k,work) >= min(k,len(posts))


def test_generated_output_is_fresh_even_when_k_exceeds_length():
    namespace = {}
    exec(python_source(PREFIX,"mapping"),namespace)
    for posts,k in [([],0),([{"score":10,"id":0}],8),([{"score":10,"id":0}],0)]:
        result = namespace["optimized"](posts,k)
        assert result == posts[:k]
        assert result is not posts
        result.append({"score":-1,"id":1})
        assert len(posts) <= 1


@pytest.mark.parametrize("representation",["mapping","tuple"])
def test_indexed_guard_matches_formal_conditions_at_edges(tmp_path,representation):
    key = "(-p['score'],p['id'])" if representation=="mapping" else "(-p[0],p[1])"
    before = extracted(tmp_path,f"def top_posts(posts,k):\n    return sorted(posts,key=lambda p: {key})[:k]\n")
    after = extracted(tmp_path,"def top_posts(posts,k):\n    return posts[:k]\n")
    from tq.verify_change import adapt
    for selected in [(),("sorted",),B,("dominates",)]:
        wrapper = compile_wrapper(wrapper_source(before,after,representation,selected))
        for values,k in backend.small_inputs(2):
            posts = adapt(values,representation)
            assert wrapper["condition"](posts,k) == all(backend.conditions(values,k)[name] for name in selected)


def test_lean_rejects_cost_model_that_removes_required_writes(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN for lower-bound rejection check")
    source,names = proof_source(SimpleNamespace(expression=REFERENCE),SimpleNamespace(expression=PREFIX),"fixture")
    broken = source.replace("+ min k (evalSource e xs k).length", "+ 0")
    assert broken != source
    path = tmp_path/"Broken.lean"
    path.write_text(broken)
    assert backend.check_proof(path,lean,names)["status"] == "unknown"
