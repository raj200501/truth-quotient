"""tq optimize: guarded rewrite, template recognition, differential checks, and the --apply loop."""
import json
import os
from pathlib import Path
import subprocess

import pytest

from tq import certify as backend
from tq.merkle import snapshot_paths
from tq.optimality import B
from tq.optimize import (HEAP_MIN_N, _Overlay, choose, compile_rewritten, differential_check, guard_name, line_map,
                         main, outside_domain_inputs, recognize, rewrite_module)
from tq.python_subset import SourceView, Unsupported, extract
from tq.verify_change import find_lean

RANKING = "def rank_key(post):\n    return (-post['score'], post['id'])\n"
POSTS = '''"""Feed helpers."""
from .ranking import rank_key


def top_posts(posts, k):
    """Highest-ranked k posts."""
    ranked = sorted(posts, key=rank_key)
    return ranked[:k]
'''
TUPLES = "def top_posts(items, n):\n    return sorted(items, key=lambda p: (-p[0], p[1]))[:n]\n"


def view_of(tmp_path, files):
    for name, text in files.items():
        (tmp_path/name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path/name).write_text(text)
    return SourceView(tmp_path, snapshot_paths(tmp_path, list(files)))


def rewritten(tmp_path, files, path, representation, rule="prefix"):
    view = view_of(tmp_path, files)
    before = extract(view, path, "top_posts")
    text = rewrite_module(files[path], "top_posts", before.arguments, representation, rule)
    return view, before, text, _Overlay(view, path, text.encode())


def test_rewrite_keeps_original_body_and_is_recognized(tmp_path):
    files = {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}
    view, before, text, overlay = rewritten(tmp_path, files, "feed/posts.py", "mapping")
    assert "    ranked = sorted(posts, key=rank_key)\n    return ranked[:k]\n" in text
    assert "    if _tq_top_posts_guard(posts, k):\n        return posts[:k]\n" in text
    assert recognize(view, "feed/posts.py", "top_posts") is None
    template = recognize(overlay, "feed/posts.py", "top_posts")
    assert template and template["fallback"].expression == before.expression


def test_tuple_representation_uses_own_parameter_names(tmp_path):
    _, _, text, overlay = rewritten(tmp_path, {"posts.py": TUPLES}, "posts.py", "tuple")
    assert "return items[:n]" in text
    assert recognize(overlay, "posts.py", "top_posts")["representation"] == "tuple"


@pytest.mark.parametrize("rule,tamper", [
    ("prefix", ("return m == 0 or", "return True or")),           # weakened guard
    ("prefix", ("type(k) is not int or k < 0", "k < 0")),         # weakened domain check
    ("prefix", ("return posts[:k]", "return posts[:k + 1]")),     # different fast path
    ("prefix", ("ranked = sorted(posts, key=rank_key)", "ranked = posts")),  # changed fallback
    ("heap", ("\n                and set(map(type, map(itemgetter('id'), posts))) <= {int}", "")),  # no ID type check
    ("heap", ("<= {int}", "<= {int, float}")),                      # admits NaN
    ("heap", ("heapq.nsmallest(k, posts", "heapq.nsmallest(k + 1, posts")),  # different fast path
    ("heap", ("heapq.nsmallest(k, posts, key=rank_key)", "heapq.nsmallest(k, posts, key=lambda p: (-p['score'], -p['id']))")),
    ("heap", ("ranked = sorted(posts, key=rank_key)", "ranked = posts")),
])
def test_tampered_rewrite_is_not_recognized(tmp_path, rule, tamper):
    files = {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}
    view, _, text, _ = rewritten(tmp_path, files, "feed/posts.py", "mapping", rule)
    assert recognize(_Overlay(view, "feed/posts.py", text.encode()), "feed/posts.py", "top_posts")["rule"] == rule
    changed = text.replace(*tamper, 1)
    assert changed != text
    assert recognize(_Overlay(view, "feed/posts.py", changed.encode()), "feed/posts.py", "top_posts") is None


@pytest.mark.parametrize("rule", ["prefix", "heap"])
@pytest.mark.parametrize("representation,files,path", [
    ("mapping", {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}, "feed/posts.py"),
    ("tuple", {"posts.py": TUPLES}, "posts.py")])
def test_guard_matches_its_condition_and_rewrite_matches_original(tmp_path, representation, files, path, rule):
    _, before, text, overlay = rewritten(tmp_path, files, path, representation, rule)
    template = recognize(overlay, path, "top_posts")
    assert template["rule"] == rule
    namespace = compile_rewritten(text, "top_posts", template)
    counts = differential_check(before.function, namespace["top_posts"], namespace[guard_name("top_posts", rule)],
                                representation, backend.generated_workload(), rule)
    assert counts["small_inputs"] > 10000 and counts["stress_inputs"] > 100 and counts["fast_path_taken"] > 0
    assert counts["outside_domain"] == len(outside_domain_inputs(representation))


def test_differential_check_rejects_a_wrong_guard(tmp_path):
    files = {"posts.py": TUPLES}
    _, before, text, overlay = rewritten(tmp_path, files, "posts.py", "tuple")
    namespace = compile_rewritten(text, "top_posts", recognize(overlay, "posts.py", "top_posts"))
    always = lambda posts, k: type(posts) is list and type(k) is int and k >= 0
    unguarded = lambda posts, k: posts[:k] if always(posts, k) else before.function(posts, k)
    with pytest.raises(Unsupported):
        differential_check(before.function, unguarded, always, "tuple", backend.generated_workload())


def test_heap_guard_without_type_checks_is_caught_on_nan(tmp_path):
    """nsmallest and sorted disagree on NaN scores; a guard that only checks k must be rejected."""
    _, before, text, overlay = rewritten(tmp_path, {"posts.py": TUPLES}, "posts.py", "tuple", "heap")
    import heapq
    key = lambda p: (-p[0], p[1])
    weak = lambda posts, k: (type(posts) is list and type(k) is int and 0 <= k < len(posts)
                             and len(posts) >= HEAP_MIN_N)
    rewritten_fn = lambda posts, k: heapq.nsmallest(k, posts, key=key) if weak(posts, k) else before.function(posts, k)
    with pytest.raises(Unsupported, match="outside the domain"):
        differential_check(before.function, rewritten_fn, weak, "tuple", backend.generated_workload(), "heap")


def test_heap_rewrite_adds_one_import_and_reuses_an_existing_alias():
    added = rewrite_module(TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    assert added.startswith("import heapq\n\n\n") and "return heapq.nsmallest(n, items, key=lambda p: (-p[0], p[1]))" in added
    aliased = rewrite_module("import heapq as hq\n" + TUPLES, "top_posts", ["items", "n"], "tuple", "heap")
    assert aliased.count("import heapq") == 1 and "return hq.nsmallest(n, items" in aliased
    with pytest.raises(Unsupported):
        rewrite_module("from x import heapq\n" + TUPLES, "top_posts", ["items", "n"], "tuple", "heap")


@pytest.mark.parametrize("rule", ["prefix", "heap"])
def test_existing_guard_name_is_refused(rule):
    source = TUPLES + f"\n\ndef {guard_name('top_posts', rule)}(items, n):\n    return False\n"
    with pytest.raises(Unsupported):
        rewrite_module(source, "top_posts", ["items", "n"], "tuple", rule)


def test_choose_picks_the_fastest_checked_rewrite_only_if_faster():
    fast = {"rule": "heap", "status": "checked", "speed": {"speedup": 3.0}}
    slow = {"rule": "prefix", "status": "checked", "speed": {"speedup": 0.6}}
    failed = {"rule": "heap", "status": "unknown"}
    assert choose([slow, fast], False) is fast
    assert choose([slow, failed], False) is None
    assert choose([slow, failed], True) is slow
    assert choose([failed], True) is None


def test_line_map_follows_unchanged_lines():
    assert line_map("a\nb\nc\n", "a\nnew\nb\nc\n") == {1: 1, 2: 3, 3: 4}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    root = tmp_path/"repo"
    (root/"feed").mkdir(parents=True)
    (root/"feed/__init__.py").write_text("")
    (root/"feed/ranking.py").write_text(RANKING)
    (root/"feed/posts.py").write_text(POSTS)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init")
    return root


@pytest.fixture
def lean():
    found = find_lean(os.environ.get("TQ_LEAN"))
    if not found:
        pytest.skip("Set TQ_LEAN to run the Lean-checked optimize loop")
    return found


def run(repo, output, lean, *extra):
    lean_args = ["--lean", lean] if lean else []
    code = main(["--worktree", str(repo), "--file", "feed/posts.py", "--function", "top_posts",
                 "--output", str(output), *lean_args, "--rounds", "1", *extra])
    return code, json.loads((output/"report.json").read_text())


def test_apply_commits_in_new_worktree_and_reaches_fixed_point(repo, tmp_path, lean):
    (repo/"NOTES.md").write_text("uncommitted\n")
    original = (repo/"feed/posts.py").read_text()
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower", "--apply", "--into", str(tmp_path/"applied"))
    assert code == 0 and report["status"] == "applied", report
    assert report["optimality"]["proof"]["status"] == "checked"
    applied = report["applied"]
    assert applied["carried_over_uncommitted"]["added"] == ["NOTES.md"]
    # The user's checkout is untouched; the branch has carry-over commit, then the rewrite.
    assert (repo/"feed/posts.py").read_text() == original
    target = Path(applied["worktree"])
    assert git(target, "rev-parse", "HEAD") == applied["commit"]
    assert git(target, "rev-parse", "HEAD~1") == applied["base_commit"]
    assert git(target, "diff", "--name-only", "HEAD~1", "HEAD") == "feed/posts.py"
    assert "TQ-Candidate-Root: " + applied["root"] in git(target, "log", "-1", "--format=%B")
    assert (tmp_path/"out/certificate.json").is_file()
    code, again = run(target, tmp_path/"again", lean, "--apply")
    assert code == 0 and again["status"] == "already_optimized"


def test_dry_run_writes_patch_only(repo, tmp_path, lean):
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower")
    assert code == 0 and report["status"] == "checked" and report["rule"] == "prefix"
    assert "+        return posts[:k]" in (tmp_path/"out/optimize.patch").read_text()
    assert git(repo, "status", "--porcelain") == ""
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_in_place_writes_this_checkout_uncommitted(repo, tmp_path, lean):
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower", "--in-place")
    assert code == 0 and report["status"] == "applied" and report["fixed_point"]
    assert git(repo, "status", "--porcelain") == "M feed/posts.py"


def test_slower_rewrite_is_checked_but_not_applied_by_default(repo, tmp_path, lean):
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--apply")
    assert code == 2 and report["status"] == "checked_not_applied", report
    assert report["candidates"][0]["status"] == "checked" and report["candidates"][0]["speed"]["speedup"] < 1
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_existing_branch_is_reported_not_crashed(repo, tmp_path):
    git(repo, "branch", "taken")
    code, report = run(repo, tmp_path/"out", None, "--rule", "heap", "--allow-slower", "--apply", "--branch", "taken",
                       "--workload", str(random_workload(tmp_path/"w.json")))
    assert code == 2 and "Branch taken already exists" in report["reason"]
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_unsupported_reference_is_not_rewritten(repo, tmp_path, lean):
    (repo/"feed/posts.py").write_text(POSTS.replace("ranked[:k]", "ranked"))
    code, report = run(repo, tmp_path/"out", lean, "--apply")
    assert code == 2 and report["status"] == "no_rule"
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_unrelated_symlinks_do_not_block_and_are_carried_as_links(repo, tmp_path, lean):
    (repo/"AGENTS.md").write_text("notes\n")
    (repo/"CLAUDE.md").symlink_to("AGENTS.md")          # committed symlink: unknown target content
    git(repo, "add", ".")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "link")
    (repo/"LOCAL.md").symlink_to("AGENTS.md")           # uncommitted symlink to carry over
    code, report = run(repo, tmp_path/"out", lean, "--rule", "prefix", "--allow-slower", "--apply", "--into", str(tmp_path/"applied"))
    assert code == 0 and report["status"] == "applied", report
    assert report["unknown_inputs_outside_dependencies"] == 2
    assert (tmp_path/"applied/LOCAL.md").is_symlink()


def random_workload(path, sizes=(HEAP_MIN_N, 4 * HEAP_MIN_N), seed=5):
    import random
    rnd = random.Random(seed)
    cases = [{"posts": [{"score": rnd.randint(0, n), "id": i} for i in rnd.sample(range(10 * n), n)], "k": 10}
             for n in sizes]
    path.write_text(json.dumps({"cases": cases}))
    return path


def test_heap_rule_in_sliced_mode_applies_without_lean_and_lists_located_assumptions(repo, tmp_path):
    (repo/"feed/posts.py").write_text(POSTS.replace("from .ranking import rank_key\n",
                                                    "import logging\nfrom .ranking import rank_key\n\n"
                                                    "log = logging.getLogger(__name__)\n"))
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "imports")
    workload = random_workload(tmp_path/"wl.json")
    code, strict = run(repo, tmp_path/"strict", None, "--rule", "heap", "--workload", str(workload))
    assert code == 2 and "strict mode" in strict["reason"]
    code, report = run(repo, tmp_path/"out", None, "--rule", "heap", "--sliced", "--allow-slower",
                       "--workload", str(workload), "--apply", "--into", str(tmp_path/"applied"))
    assert code == 0 and report["status"] == "applied" and report["rule"] == "heap", report
    assert report["optimality"]["status"] == "not_claimed"
    assert report["validation"]["fast_path_taken"] > 0
    applied = (tmp_path/"applied/feed/posts.py").read_text().splitlines()
    kinds = {a["kind"]: a for a in report["assumptions"]}
    assert "heapq.nsmallest" in applied[kinds["library_contract"]["line"] - 1]
    assert applied[kinds["unmodeled_import_time_code"]["line"] - 1].startswith("log = logging")
    assert "TQ-Rule: heap" in git(tmp_path/"applied", "log", "-1", "--format=%B")
    code, again = run(tmp_path/"applied", tmp_path/"again", None, "--sliced")
    assert code == 0 and again["status"] == "already_optimized" and again["rule"] == "heap"


def test_auto_without_lean_still_checks_the_heap_rule(repo, tmp_path, monkeypatch):
    import tq.optimize
    monkeypatch.setattr(tq.optimize, "find_lean", lambda explicit=None: None)
    code, report = run(repo, tmp_path/"out", None, "--allow-slower", "--workload", str(random_workload(tmp_path/"w.json")))
    summary = report["candidates_summary"]
    assert code == 0 and report["rule"] == "heap", report
    assert summary["prefix"].startswith("unknown: No Lean checker")
