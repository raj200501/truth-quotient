"""tq optimize: guarded rewrite, template recognition, differential checks, and the --apply loop."""
import json
import os
from pathlib import Path
import subprocess

import pytest

from tq import certify as backend
from tq.merkle import snapshot_paths
from tq.optimality import B
from tq.optimize import (_Overlay, compile_rewritten, differential_check, guard_name, main, outside_domain_inputs,
                         recognize, rewrite_module)
from tq.python_subset import PREFIX, SourceView, Unsupported, extract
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


def rewritten(tmp_path, files, path, representation):
    view = view_of(tmp_path, files)
    before = extract(view, path, "top_posts")
    text = rewrite_module(files[path], "top_posts", before.arguments, representation, PREFIX)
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


@pytest.mark.parametrize("tamper", [
    ("return m == 0 or", "return True or"),           # weakened guard
    ("type(k) is not int or k < 0", "k < 0"),         # weakened domain check
    ("return posts[:k]", "return posts[:k + 1]"),     # different fast path
    ("ranked = sorted(posts, key=rank_key)", "ranked = posts"),  # changed fallback
])
def test_tampered_rewrite_is_not_recognized(tmp_path, tamper):
    files = {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}
    view, _, text, _ = rewritten(tmp_path, files, "feed/posts.py", "mapping")
    changed = text.replace(*tamper, 1)
    assert changed != text
    assert recognize(_Overlay(view, "feed/posts.py", changed.encode()), "feed/posts.py", "top_posts") is None


@pytest.mark.parametrize("representation,files,path", [
    ("mapping", {"feed/__init__.py": "", "feed/ranking.py": RANKING, "feed/posts.py": POSTS}, "feed/posts.py"),
    ("tuple", {"posts.py": TUPLES}, "posts.py")])
def test_guard_matches_condition_b_and_rewrite_matches_original(tmp_path, representation, files, path):
    _, before, text, overlay = rewritten(tmp_path, files, path, representation)
    namespace = compile_rewritten(text, "top_posts", recognize(overlay, path, "top_posts"))
    counts = differential_check(before.function, namespace["top_posts"], namespace[guard_name("top_posts")],
                                representation, backend.generated_workload())
    assert counts["small_inputs"] > 10000 and counts["fast_path_taken"] > 0
    assert counts["outside_domain"] == len(outside_domain_inputs(representation))


def test_differential_check_rejects_a_wrong_guard(tmp_path):
    files = {"posts.py": TUPLES}
    _, before, text, overlay = rewritten(tmp_path, files, "posts.py", "tuple")
    namespace = compile_rewritten(text, "top_posts", recognize(overlay, "posts.py", "top_posts"))
    always = lambda posts, k: type(posts) is list and type(k) is int and k >= 0
    unguarded = lambda posts, k: posts[:k] if always(posts, k) else before.function(posts, k)
    with pytest.raises(Unsupported):
        differential_check(before.function, unguarded, always, "tuple", backend.generated_workload())


def test_existing_guard_name_is_refused():
    source = TUPLES + "\n\ndef _tq_top_posts_guard(items, n):\n    return False\n"
    with pytest.raises(Unsupported):
        rewrite_module(source, "top_posts", ["items", "n"], "tuple", PREFIX)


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
    code = main(["--worktree", str(repo), "--file", "feed/posts.py", "--function", "top_posts",
                 "--output", str(output), "--lean", lean, "--rounds", "1", *extra])
    return code, json.loads((output/"report.json").read_text())


def test_apply_commits_in_new_worktree_and_reaches_fixed_point(repo, tmp_path, lean):
    (repo/"NOTES.md").write_text("uncommitted\n")
    original = (repo/"feed/posts.py").read_text()
    code, report = run(repo, tmp_path/"out", lean, "--apply", "--into", str(tmp_path/"applied"))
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
    code, report = run(repo, tmp_path/"out", lean)
    assert code == 0 and report["status"] == "proved"
    assert "+        return posts[:k]" in (tmp_path/"out/optimize.patch").read_text()
    assert git(repo, "status", "--porcelain") == ""
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_in_place_writes_this_checkout_uncommitted(repo, tmp_path, lean):
    code, report = run(repo, tmp_path/"out", lean, "--in-place")
    assert code == 0 and report["status"] == "applied" and report["fixed_point"]
    assert git(repo, "status", "--porcelain") == "M feed/posts.py"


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
    code, report = run(repo, tmp_path/"out", lean, "--apply", "--into", str(tmp_path/"applied"))
    assert code == 0 and report["status"] == "applied", report
    assert report["unknown_inputs_outside_dependencies"] == 2
    assert (tmp_path/"applied/LOCAL.md").is_symlink()
