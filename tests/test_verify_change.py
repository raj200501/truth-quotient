"""Actual Git source changes must drive models and certificates, never labels."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from tq.merkle import snapshot_commit, snapshot_worktree
from tq.python_subset import (PREFIX, REFERENCE, SORT_PREFIX, SourceView, Unsupported, extract)
from tq.verify_change import (check_certificate, compile_wrapper, find_lean, infer_shortcut, main,
                             source_proof, verify, wrapper_source)


KEY = "def rank_key(post):\n    return (-post['score'], post['id'])\n"
REFERENCE_SOURCE = "from .ranking import rank_key\ndef top_posts(posts, k):\n    ordered = sorted(posts, key=rank_key)\n    return ordered[:k]\n"
CANDIDATE_SOURCE = "from .ranking import rank_key\ndef top_posts(posts, k):\n    return posts[:k]\n"


def git(root,*args):
    return subprocess.run(["git","-C",str(root),*args],capture_output=True,check=True).stdout.decode().strip()


def repository(tmp_path):
    root = tmp_path/"repo"
    root.mkdir()
    (root/"app").mkdir()
    (root/"app/__init__.py").write_text("")
    (root/"app/ranking.py").write_text(KEY)
    (root/"app/feed.py").write_text(REFERENCE_SOURCE)
    git(root,"init","-q")
    git(root,"add",".")
    git(root,"-c","user.name=TQ fixture","-c","user.email=fixture@example.invalid","commit","-qm","baseline")
    commit = git(root,"rev-parse","HEAD")
    (root/"app/feed.py").write_text(CANDIDATE_SOURCE)
    return root,commit


def views(root,commit):
    return SourceView(root,snapshot_commit(root,commit),commit),SourceView(root,snapshot_worktree(root))


def test_real_sources_lower_to_models_and_capture_imported_helpers(tmp_path):
    root,commit = repository(tmp_path)
    before,after = views(root,commit)
    reference = extract(before,"app/feed.py","top_posts")
    candidate = extract(after,"app/feed.py","top_posts")
    assert reference.expression == REFERENCE and candidate.expression == PREFIX
    assert "app/ranking.py" in reference.dependencies
    assert infer_shortcut(reference,candidate) == ("top-k",("prefixSorted","prefixOutranksTail"))
    posts = [{"score":s,"id":i} for i,s in enumerate([10,8,11,5])]
    assert [p["score"] for p in reference.function(posts,2)] == [11,10]
    assert [p["score"] for p in candidate.function(posts,2)] == [10,8]


def test_cached_helpers_remain_in_each_functions_dependency_manifest(tmp_path):
    root,commit = repository(tmp_path)
    view = views(root,commit)[0]
    first = extract(view,"app/feed.py","top_posts")
    second = extract(view,"app/feed.py","top_posts")
    assert first.dependencies == second.dependencies
    assert "app/ranking.py" in second.dependencies


@pytest.mark.parametrize("body",[
    "return posts[::-1]", "return posts[:k+1]", "posts.clear()\n    return posts[:k]",
    "return sorted(posts, key=lambda p: (-p['score'], -p['id']))[:k]",
    "return sorted(posts, key=lambda p: -p['score'])[:k]",
    "return custom_sort(posts)[:k]",
    "return sorted(posts, key=lambda p: (-p['score'], p['id']), reverse=True)[:k]",
])
def test_unsupported_or_different_semantics_are_unknown_instead_of_silently_certified(tmp_path,body):
    root,commit = repository(tmp_path)
    (root/"app/feed.py").write_text("def top_posts(posts,k):\n    "+body+"\n")
    with pytest.raises(Unsupported):
        extract(views(root,commit)[1],"app/feed.py","top_posts")


def test_module_level_code_is_not_executed_or_certified(tmp_path):
    root,commit = repository(tmp_path)
    sentinel = root/"should-not-exist"
    (root/"app/feed.py").write_text(f"open({str(sentinel)!r}, 'w').write('bad')\n"+CANDIDATE_SOURCE)
    with pytest.raises(Unsupported,match="Module-level"):
        extract(views(root,commit)[1],"app/feed.py","top_posts")
    assert not sentinel.exists()


def test_generated_guard_uses_actual_functions_and_falls_back_on_counterexample(tmp_path):
    root,commit = repository(tmp_path)
    before_view,after_view = views(root,commit)
    before,after = extract(before_view,"app/feed.py","top_posts"),extract(after_view,"app/feed.py","top_posts")
    wrapper = compile_wrapper(wrapper_source(before,after,"mapping",("prefixSorted","prefixOutranksTail")))
    for scores,expected in [([10,8,1,5],True),([10,8,11,5],False)]:
        posts = [{"score":s,"id":i} for i,s in enumerate(scores)]
        assert wrapper["condition"](posts,2) is expected
        assert wrapper["guarded"](posts,2) == before.function(posts,2)
    assert not wrapper["condition"]([], -1)
    with pytest.raises(ValueError):
        wrapper["guarded"]([], -1)


def test_imported_ranking_change_is_detected_even_when_entrypoint_is_unchanged(tmp_path):
    root,commit = repository(tmp_path)
    (root/"app/feed.py").write_text(REFERENCE_SOURCE)
    (root/"app/ranking.py").write_text(KEY.replace("-post['score']","post['score']"))
    with pytest.raises(Unsupported,match="Descending"):
        extract(views(root,commit)[1],"app/feed.py","top_posts")


def test_missing_checker_never_approves_actual_source_change(tmp_path):
    root,commit = repository(tmp_path)
    output = tmp_path/"results"
    args = SimpleNamespace(base=commit,worktree=root,output=output,workload=None,file=["app/feed.py"],
                           function=None,lean=str(tmp_path/"no-lean"),rounds=1,check=None)
    assert verify(args)==2
    report = json.loads((output/"report.json").read_text())
    assert report["status"]=="unknown" and report["functions"][0]["status"]=="unknown"


def test_real_pipeline_source_theorems_and_stale_certificate(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN for actual source-to-proof integration")
    root,commit = repository(tmp_path)
    workload = tmp_path/"workload.json"
    workload.write_text(json.dumps({"cases":[{"posts":[{"score":s,"id":i} for i,s in enumerate(scores)],"k":2}
                                           for scores in [[10,8,1,5],[10,8,11,5]]]}))
    output = tmp_path/"results"
    args = SimpleNamespace(base=commit,worktree=root,output=output,workload=workload,file=["app/feed.py"],
                           function=None,lean=lean,rounds=1,check=None)
    assert verify(args)==0
    report = json.loads((output/"report.json").read_text())
    row = report["functions"][0]
    assert row["status"]=="conditional_in_extracted_model", row
    assert row["coverage"]=={"accepted":1,"total":2,"fraction":0.5}
    assert row["unconditional_equivalence"]=="disproved"
    assert "app/ranking.py" in row["baseline"]["dependencies"]
    optimality = row["optimality"]
    assert optimality["status"] == "proven_in_cost_model", optimality
    assert optimality["proposed_change_status"] == "proven_in_cost_model"
    assert optimality["coverage"] == {"accepted":1,"total":2,"fraction":0.5}
    assert optimality["global_guard_strategy_optimality"] == "unknown"
    assert "TruthQuotient.optimized_minimum" in optimality["proof"]["theorems"]
    assert check_certificate(output/"certificate.json",root)["status"]=="current"
    args.check = output/"certificate.json"
    args.require_optimality = True
    assert verify(args)==0
    guard = output/row["artifact_directory"]/"Guard.py"
    original = guard.read_text()
    guard.write_text(original+"# modified after verification\n")
    assert check_certificate(output/"certificate.json",root)["status"]=="stale"
    guard.write_text(original)
    assert check_certificate(output/"certificate.json",root)["status"]=="current"
    optimized = output/row["artifact_directory"]/"optimization/Optimized.py"
    original_optimized = optimized.read_text()
    optimized.write_text(original_optimized.replace("[:k]", ""))
    assert check_certificate(output/"certificate.json",root)["status"]=="stale"
    optimized.write_text(original_optimized)
    (root/"app/ranking.py").write_text(KEY+"# changed after proof\n")
    assert check_certificate(output/"certificate.json",root)["status"]=="stale"


@pytest.mark.parametrize("source,expected",[
    ("from .ranking import rank_key\ndef top_posts(posts,k):\n    return sorted(posts[:k],key=rank_key)\n","conditional_in_extracted_model"),
    ("from .ranking import rank_key\ndef top_posts(posts,k):\n    return sorted(posts,key=rank_key)[:k]\n","proven_in_extracted_model"),
])
def test_same_pipeline_handles_second_shortcut_and_equivalent_refactor(tmp_path,source,expected):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN for actual source-to-proof integration")
    root,commit = repository(tmp_path)
    (root/"app/feed.py").write_text(source)
    workload = tmp_path/"workload.json"
    workload.write_text(json.dumps({"cases":[{"posts":[{"score":s,"id":i} for i,s in enumerate([8,10,1,5])],"k":2}]}))
    output = tmp_path/"results"
    args = SimpleNamespace(base=commit,worktree=root,output=output,workload=workload,file=["app/feed.py"],
                           function=None,lean=lean,rounds=1,check=None)
    assert verify(args)==0
    row = json.loads((output/"report.json").read_text())["functions"][0]
    assert row["status"]==expected,row
    assert row["coverage"]["fraction"]==1.0
    assert row["optimality"]["status"]=="proven_in_cost_model"
    assert row["optimality"]["proposed_change_status"]=="unknown"
    # The dominates guard covers an unsorted prefix, whereas the generated
    # minimum requires B. Never transfer the broader correctness coverage.
    assert row["optimality"]["coverage"]["accepted"]==0
    # Correctness-only certificates must not pass an explicit minimum gate.
    args.check = output/"certificate.json"
    args.require_optimality = True
    assert verify(args)==2


def test_changed_module_initialization_is_an_explicit_unknown_obligation(tmp_path):
    root,commit = repository(tmp_path)
    (root/"app/feed.py").write_text("from .ranking import rank_key\nfrom unknown import side_effect\n"+
                                   "def top_posts(posts,k):\n    return posts[:k]\n")
    args = SimpleNamespace(base=commit,worktree=root,output=tmp_path/"results",workload=None,file=["app/feed.py"],
                           function=None,lean=str(tmp_path/"no-lean"),rounds=1,check=None)
    assert verify(args)==2
    report = json.loads((args.output/"report.json").read_text())
    assert any(row.get("scope")=="module_initialization" and row["status"]=="unknown" for row in report["functions"])


# An affected file whose function is nested too deeply crashed `tq verify-change` with RecursionError (3.12 and later
# parse it, and comparing the function recursed), and on 3.11, whose parser gives up, the file left the candidates
# without a word. Either way it now gets an unknown row with the reason. "parser" makes the parser give up on any
# version.
DEEP = ("from .ranking import rank_key\ndef top_posts(posts, k):\n    total = " + " + ".join(["1"] * 3000)
        + "\n    ordered = sorted(posts, key=rank_key)\n    return ordered[:k]\n")


@pytest.mark.parametrize("parser", ["real", "parser gives up"])
def test_a_function_nested_too_deeply_gets_an_unknown_row(tmp_path, monkeypatch, capsys, parser):
    root = tmp_path/"repo"
    (root/"app").mkdir(parents=True)
    (root/"app/__init__.py").write_text("")
    (root/"app/ranking.py").write_text(KEY)
    (root/"app/feed.py").write_text(DEEP)
    git(root,"init","-q")
    git(root,"add",".")
    git(root,"-c","user.name=TQ fixture","-c","user.email=fixture@example.invalid","commit","-qm","baseline")
    (root/"app/ranking.py").write_text(KEY.replace("(", "(  # unchanged behaviour\n        ", 1))
    if parser == "parser gives up":
        real_parse = ast.parse

        def parse(source, filename="<unknown>", *args, **kwargs):     # what Python 3.11 does with app/feed.py
            if filename == "app/feed.py":
                raise RecursionError("maximum recursion depth exceeded during ast construction")
            return real_parse(source, filename, *args, **kwargs)

        monkeypatch.setattr(ast, "parse", parse)
    output = tmp_path/"results"
    assert main(["--base","HEAD","--worktree",str(root),"--output",str(output),"--lean",str(tmp_path/"no-lean"),
                 "--rounds","1"]) == 2
    report = json.loads((output/"report.json").read_text())
    [row] = [row for row in report["functions"] if row["path"] == "app/feed.py"]
    if parser == "real" and sys.version_info >= (3, 12):
        assert (row["function"], row["reason"]) == ("top_posts", "Expressions nested too deeply to analyze")
    else:
        assert "function" not in row
        assert row["reason"] == "Cannot parse app/feed.py: expressions nested too deeply for this Python's parser"
    assert row["status"] == "unknown" and report["status"] == "unknown"


# Fifth review, D1. A Python file in the working tree that cannot be read or parsed counts as affected wherever it
# is, so a run without --file gives it an unknown row and exits 2, and --file limits the run to the named files. The
# guide did not say so.
def test_an_unparseable_file_anywhere_gets_an_unknown_row_unless_file_names_the_files(tmp_path):
    guide = " ".join((Path(__file__).resolve().parents[1]/"docs/LEAN_VERIFICATION.md").read_text(encoding="utf-8").split())
    assert ("A Python file in the working tree (tracked, or untracked and not ignored by Git) that cannot be read or "
            "parsed counts as affected, since it may import a changed file, so a run without `--file` gives it an "
            "`unknown` row and exits 2 (status `partial` if another row is proved, `unknown` if none is). `--file` "
            "limits the run to the named files") in guide
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN for actual source-to-proof integration")
    root = tmp_path/"repo"
    (root/"app").mkdir(parents=True)
    (root/"tools").mkdir()
    (root/"app/__init__.py").write_text("")
    (root/"app/ranking.py").write_text(KEY)
    (root/"app/feed.py").write_text(REFERENCE_SOURCE)
    (root/"tools/broken.py").write_text("def run(:\n")      # unrelated to the change, and unparseable
    git(root,"init","-q")
    git(root,"add",".")
    git(root,"-c","user.name=TQ fixture","-c","user.email=fixture@example.invalid","commit","-qm","baseline")
    (root/"app/feed.py").write_text("from .ranking import rank_key\ndef top_posts(posts,k):\n"
                                    "    return sorted(posts,key=rank_key)[:k]\n")
    workload = tmp_path/"workload.json"
    workload.write_text(json.dumps({"cases":[{"posts":[{"score":s,"id":i} for i,s in enumerate([8,10,1,5])],"k":2}]}))
    reports = {}
    for name,files in (("all",None),("named",["app/feed.py"])):
        args = SimpleNamespace(base="HEAD",worktree=root,output=tmp_path/name,workload=workload,file=files,
                               function=None,lean=lean,rounds=1,check=None)
        reports[name] = (verify(args),json.loads((tmp_path/name/"report.json").read_text()))
    code,report = reports["all"]
    rows = {row["path"]:row for row in report["functions"]}
    assert code == 2 and report["status"] == "partial"
    assert rows["tools/broken.py"]["status"] == "unknown"
    assert rows["tools/broken.py"]["reason"].startswith("Cannot parse tools/broken.py")
    assert rows["app/feed.py"]["status"] == "proven_in_extracted_model"
    code,report = reports["named"]
    assert code == 0 and [row["path"] for row in report["functions"]] == ["app/feed.py"]
