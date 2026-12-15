"""Certification must distinguish finite falsification, checked proof, and unknown."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from tq.certify import (candidate, check_proof, conditions, plan_proof, proof_source,
                        reference, resolve_lean, search, small_inputs, validate_workload)


def test_boundary_condition_and_tie_breaker():
    beyond_A = [(10,0),(8,1),(1,2),(5,3)]
    bad_tail = [(10,0),(8,1),(11,2),(5,3)]
    assert not conditions(beyond_A,2)["sorted"]
    assert conditions(beyond_A,2)["prefixOutranksTail"]
    assert candidate(beyond_A,2,"top-k") == reference(beyond_A,2)
    assert conditions(bad_tail,2)["prefixSorted"]
    assert not conditions(bad_tail,2)["prefixOutranksTail"]
    assert candidate(bad_tail,2,"top-k") != reference(bad_tail,2)
    tied = [(10,1),(10,0)]
    assert not conditions(tied,1)["prefixOutranksTail"]
    assert reference(tied,1) == [(10,0)]


def test_sound_guards_on_exhaustive_small_domain_including_zero_and_oversized_k():
    for posts,k in small_inputs(3):
        facts = conditions(posts,k)
        if facts["sorted"]:
            assert facts["prefixSorted"] and facts["prefixOutranksTail"]
        if facts["prefixSorted"] and facts["prefixOutranksTail"]:
            assert reference(posts,k) == candidate(posts,k,"top-k")
        if facts["dominates"]:
            assert reference(posts,k) == candidate(posts,k,"sort-prefix")


def test_bounded_survival_without_a_proof_plan_is_unknown():
    found,_ = search("top-k",0)
    source,_,_ = proof_source(found,"top-k")
    assert found[()]["status"] == "unknown"
    assert found[("prefixSorted",)]["status"] == "unknown"
    assert "sorry" not in source and "admit" not in source


def test_second_shortcut_reuses_the_same_rewrite_planner():
    assert plan_proof(("dominates",),"top-k") is None
    second = plan_proof(("dominates",),"sort-prefix")
    first = plan_proof(("prefixSorted","prefixOutranksTail"),"top-k")
    assert second["steps"] == first["steps"][:-1]


def test_missing_checker_and_placeholders_never_get_proof_credit(tmp_path):
    proof = tmp_path / "Proof.lean"
    proof.write_text("import Std\n")
    assert check_proof(proof,None,["claim"])["status"] == "unknown"
    proof.write_text("import Std\ntheorem invalid : False := by sorry\n")
    assert check_proof(proof,None,["invalid"])["status"] == "unknown"


def test_unapproved_axiom_in_checker_transcript_is_rejected(tmp_path,monkeypatch):
    proof = tmp_path / "Proof.lean"
    proof.write_text("import Std\n")
    fake = tmp_path / "lean"
    fake.write_text("placeholder executable")
    def run(argv,**kwargs):
        output = ("Lean (version 4.19.0, fixture)" if "--version" in argv else
                  "'TruthQuotient.claim' depends on axioms: [propext, customTrust]\n")
        return subprocess.CompletedProcess(argv,0,output,"")
    monkeypatch.setattr(subprocess,"run",run)
    result = check_proof(proof,str(fake),["claim"])
    assert result["status"] == "unknown" and "Unapproved axioms" in result["reason"]


def test_changing_the_artifact_during_checking_invalidates_result(tmp_path,monkeypatch):
    proof = tmp_path / "Proof.lean"
    proof.write_text("import Std\n")
    fake = tmp_path / "lean"
    fake.write_text("fixture")
    def run(argv,**kwargs):
        if "--version" in argv:
            return subprocess.CompletedProcess(argv,0,"Lean (version 4.19.0, fixture)","")
        proof.write_text("import Std\n-- changed during checking\n")
        return subprocess.CompletedProcess(argv,0,"'TruthQuotient.claim' does not depend on any axioms\n","")
    monkeypatch.setattr(subprocess,"run",run)
    result = check_proof(proof,str(fake),["claim"])
    assert result["status"] == "unknown" and "changed" in result["reason"]


def test_lean_proxy_keeps_its_invocation_name_until_toolchain_is_resolved(tmp_path,monkeypatch):
    proxy = tmp_path / "lean"
    target = tmp_path / "elan"
    target.write_text("proxy target")
    proxy.symlink_to(target)
    actual = tmp_path / "toolchain/bin/lean"
    actual.parent.mkdir(parents=True)
    actual.write_text("toolchain")
    def run(argv,**kwargs):
        assert Path(argv[0]).name == "lean"
        return subprocess.CompletedProcess(argv,0,str(actual.parent.parent)+"\n","")
    monkeypatch.setattr(subprocess,"run",run)
    assert resolve_lean(str(proxy)) == str(actual)


def test_context_links_source_flows_and_reproducible_regressions(tmp_path):
    from tq.review_context import build_context
    root = Path(__file__).resolve().parents[1]
    context = build_context(root,tmp_path)
    assert context["status"] == "indexed"
    assert "tq/lean/TopK.lean" in context["flows"]["proof_boundary"]["observed_source_hashes"]
    assert any(r["id"] == "tie-breaker" for r in context["regression_cases"])


def test_readable_report_labels_the_actual_guarded_policy(tmp_path):
    from tq.certify import write_readable_report
    names = ["sorted","prefixSorted_and_prefixOutranksTail","prefixSorted_and_dominates","dominates"]
    report = {"shortcut":"top-k","proof":{"status":"checked"},"runtime":{"status":"unknown"},
              "order":"fixed","scope":"model",
              "workload":{"coverage":{name:{"satisfying_cases":1,"total_cases":2} for name in names}},
              "conditions":{name:{"status":"proven" if name != "dominates" else "disproved"} for name in names}}
    write_readable_report(report,tmp_path)
    text = (tmp_path / "report.txt").read_text()
    assert "D (prefixSorted_and_dominates)" in text
    assert "condition status=disproved" not in text


def test_real_lean_checker_accepts_exact_safe_theorem(tmp_path):
    lean = os.environ.get("TQ_LEAN") or shutil.which("lean")
    if not lean:
        pytest.skip("Set TQ_LEAN to run the kernel integration test")
    proof = tmp_path / "Proof.lean"
    proof.write_text("import Std\nnamespace TruthQuotient\ntheorem safe : True := by trivial\n"
                     "end TruthQuotient\n#print axioms TruthQuotient.safe\n")
    checked = check_proof(proof,lean,["safe"])
    assert checked["status"] == "checked", checked
    proof.write_text(proof.read_text().replace("True := by trivial","False := by contradiction"))
    rejected = check_proof(proof,lean,["safe"])
    assert rejected["status"] == "unknown" and rejected["exit_code"] != 0


@pytest.mark.parametrize("k,posts",[(-1,[]),(True,[]),(1,[{"score":1,"id":0},{"score":2,"id":0}])])
def test_workload_rejects_out_of_model_inputs(k,posts):
    with pytest.raises(ValueError):
        validate_workload({"cases":[{"k":k,"posts":posts}]})


def test_exact_condition_is_emitted_only_where_bounded_search_finds_no_slack():
    for shortcut, combo in [("top-k", ("prefixSorted", "prefixOutranksTail")), ("sort-prefix", ("dominates",))]:
        found, _ = search(shortcut, 3)
        source, _, all_names = proof_source(found, shortcut)
        assert "not_necessary_example" not in found[combo]
        assert found[combo]["exact_theorem"] == "TruthQuotient.exact_condition"
        assert "exact_condition" in all_names and "theorem exact_condition" in source
        # "sorted" is sufficient but strictly stronger: correct at k = 0 even when unsorted.
        assert "not_necessary_example" in found[("sorted",)]
        assert "exact_theorem" not in found[("sorted",)]


def test_exact_condition_matches_correctness_on_the_small_domain():
    for posts, k in small_inputs(3):
        facts = conditions(posts, k)
        B = facts["prefixSorted"] and facts["prefixOutranksTail"]
        assert B == (reference(posts, k) == candidate(posts, k, "top-k"))
        assert facts["dominates"] == (reference(posts, k) == candidate(posts, k, "sort-prefix"))


@pytest.mark.skipif(not os.environ.get("TQ_LEAN"), reason="set TQ_LEAN to the pinned Lean 4.19.0 binary")
def test_lean_checks_the_exact_condition_theorems(tmp_path):
    lean = resolve_lean(os.environ["TQ_LEAN"])
    for shortcut in ("top-k", "sort-prefix"):
        found, _ = search(shortcut, 2)
        source, _, all_names = proof_source(found, shortcut)
        proof = tmp_path / f"{shortcut}.lean"
        proof.write_text(source)
        audit = check_proof(proof, lean, all_names)
        assert audit["status"] == "checked", audit.get("reason")
        assert "TruthQuotient.exact_condition" in audit["theorems"]
