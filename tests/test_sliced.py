"""Sliced mode: unknowns stay local, unmodeled code becomes located assumptions, idioms are proved once."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from tq import certify as backend
from tq import loop_idioms
from tq.merkle import snapshot_worktree
from tq.python_subset import PREFIX, REFERENCE, SourceView, Unsupported, extract
from tq.verify_change import find_lean, verify


KEY = "def rank_key(post):\n    return (-post['score'], post['id'])\n"
REFERENCE_SOURCE = ("from .ranking import rank_key\n"
                    "def top_posts(posts, k):\n    ordered = sorted(posts, key=rank_key)\n    return ordered[:k]\n")
POSTS = [{"score": s, "id": i} for i, s in enumerate([10, 8, 11, 5])]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout.decode().strip()


def repository(tmp_path, feed, init="", extra=None):
    root = tmp_path / "repo"
    (root / "app").mkdir(parents=True)
    (root / "app/__init__.py").write_text(init)
    (root / "app/ranking.py").write_text(KEY)
    (root / "app/feed.py").write_text(feed)
    for name, text in (extra or {}).items():
        (root / name).write_text(text)
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "-c", "user.name=TQ fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "baseline")
    return root


def view(root, sliced=True):
    return SourceView(root, snapshot_worktree(root), sliced=sliced)


def test_unrelated_module_code_becomes_located_assumptions_instead_of_a_refusal(tmp_path):
    sentinel = tmp_path / "should-not-exist"
    feed = ("import json\nimport numpy as np\nLIMIT = compute()\n"
            f"open({str(sentinel)!r}, 'w').write('bad')\n" + REFERENCE_SOURCE)
    root = repository(tmp_path, feed)
    with pytest.raises(Unsupported, match="Module-level"):
        extract(view(root, sliced=False), "app/feed.py", "top_posts")
    result = extract(view(root), "app/feed.py", "top_posts")
    assert result.expression == REFERENCE and result.mode == "sliced"
    assert [(a["line"], a["effect"]) for a in result.assumptions] == [
        (2, "third-party-import"), (3, "assignment"), (4, "call")]
    assert all(a["path"] == "app/feed.py" for a in result.assumptions)
    assert result.trusted_imports == ["json"]
    assert [p["score"] for p in result.function(POSTS, 2)] == [11, 10]
    assert not sentinel.exists()   # nothing from the repository was executed
    assert {"mode", "assumptions", "idioms", "trusted_imports"} <= set(result.manifest())


def test_inert_module_code_needs_no_assumption_and_strict_manifests_keep_their_keys(tmp_path):
    feed = ('"""Feed ranking."""\nfrom __future__ import annotations\nfrom typing import TYPE_CHECKING\n'
            "if TYPE_CHECKING:\n    from .models import Post\n"
            "__all__ = ['top_posts']\nVERSION = (1, -2)\n"
            "def unrelated(x, flag=None):\n    return x\n"
            "class Plain:\n    size = 3\n    def area(self):\n        return self.size\n"
            + REFERENCE_SOURCE + "if __name__ == '__main__':\n    print(top_posts([], 0))\n")
    root = repository(tmp_path, feed)
    result = extract(view(root), "app/feed.py", "top_posts")
    assert result.expression == REFERENCE and result.assumptions == [] and result.trusted_imports == ["typing"]
    strict = extract(view(repository(tmp_path / "s", REFERENCE_SOURCE), sliced=False), "app/feed.py", "top_posts")
    assert "assumptions" not in strict.manifest() and "mode" not in strict.manifest()


@pytest.mark.parametrize("module_code", [
    "rank_key = None\n",                                         # rebinds the imported helper
    "top_posts = staticmethod(top_posts)\n",                     # rebinds the target
    "def top_posts(posts, k):\n    return posts\n",              # second definition
    "sorted = reversed\n",                                       # shadows the builtin the slice uses
    "def reset():\n    global rank_key\n    rank_key = None\n",   # rebinds through `global`
    "for rank_key in []:\n    pass\n",
    "try:\n    pass\nexcept Exception as rank_key:\n    pass\n",
    "[(rank_key := None) for _ in ()]\n",                        # := binds in module scope
    "globals()['rank_key'] = None\n",
    "exec('rank_key = None')\n",
    "from .models import *\n",
    "import builtins\nbuiltins.sorted = lambda values, key: values\n",
    "rank_key.__code__ = (lambda post: post).__code__\n",
    "import sys\nsys.modules[__name__].rank_key = None\n",
    "def swap(f):\n    f.__code__ = (lambda post: post).__code__\n",   # function internals through a local
    "setattr(globals_of()['rank_key'], '__defaults__', ())\n",
])
def test_rebinding_or_patching_the_slice_is_unknown(tmp_path, module_code):
    root = repository(tmp_path, REFERENCE_SOURCE + module_code)
    with pytest.raises(Unsupported):
        extract(view(root), "app/feed.py", "top_posts")


def test_package_initializers_are_part_of_the_slice(tmp_path):
    root = repository(tmp_path, REFERENCE_SOURCE, init="import logging\nlogging.basicConfig()\n")
    with pytest.raises(Unsupported):
        extract(view(root, sliced=False), "app/feed.py", "top_posts")
    result = extract(view(root), "app/feed.py", "top_posts")
    assert [(a["path"], a["line"], a["effect"]) for a in result.assumptions] == [("app/__init__.py", 2, "call")]
    patched = repository(tmp_path / "p", REFERENCE_SOURCE, init="from . import ranking\nranking.rank_key = None\n")
    with pytest.raises(Unsupported, match="Attribute write"):
        extract(view(patched), "app/feed.py", "top_posts")
    # `import *` in an initializer rebinds only the package namespace, not app.feed's globals...
    starred = extract(view(repository(tmp_path / "w", REFERENCE_SOURCE, init="from .ranking import *\n")),
                      "app/feed.py", "top_posts")
    assert starred.expression == REFERENCE
    # ...but exec() there can reach any module.
    with pytest.raises(Unsupported, match="exec"):
        extract(view(repository(tmp_path / "e", REFERENCE_SOURCE, init="exec('pass')\n")), "app/feed.py", "top_posts")


LOOPS = {
    "break-take": ("from .ranking import rank_key\ndef top_posts(posts, k):\n    ordered = sorted(posts, key=rank_key)\n"
                   "    result = []\n    for post in ordered:\n        if len(result) >= k:\n            break\n"
                   "        result.append(post)\n    return result\n", REFERENCE),
    "break-take-eq": ("from .ranking import rank_key\ndef top_posts(posts, k):\n    result = []\n"
                      "    for post in sorted(posts, key=rank_key):\n        if k == len(result):\n            break\n"
                      "        result.append(post)\n    return result\n", REFERENCE),
    "enumerate-break-take": ("def top_posts(posts, k):\n    result = []\n    for i, post in enumerate(posts):\n"
                             "        if i >= k:\n            break\n        result.append(post)\n    return result\n", PREFIX),
    "enumerate-filter-take": ("from .ranking import rank_key\ndef top_posts(posts, k):\n    picked = []\n"
                              "    for i, post in enumerate(sorted(posts, key=rank_key)):\n        if i < k:\n"
                              "            picked.append(post)\n    return picked\n", REFERENCE),
    "recursive-take": ("from .ranking import rank_key\ndef take(xs, k):\n    if k <= 0 or not xs:\n        return []\n"
                       "    return [xs[0]] + take(xs[1:], k - 1)\n"
                       "def top_posts(posts, k):\n    return take(sorted(posts, key=rank_key), k)\n", REFERENCE),
    "recursive-target": ("def top_posts(posts, k):\n    if not posts or k == 0:\n        return []\n"
                         "    return [posts[0]] + top_posts(posts[1:], k - 1)\n", PREFIX),
}


@pytest.mark.parametrize("label", sorted(LOOPS))
def test_loop_and_recursion_idioms_lower_through_their_lemmas(tmp_path, label):
    source, expected = LOOPS[label]
    root = repository(tmp_path, source)
    with pytest.raises(Unsupported):
        extract(view(root, sliced=False), "app/feed.py", "top_posts")
    result = extract(view(root), "app/feed.py", "top_posts")
    assert result.expression == expected and not result.cost_faithful
    idiom = "recursive-take" if label == "recursive-target" else label
    assert [i["idiom"] for i in result.idioms] == [idiom]
    assert result.idioms[0]["lean_lemma"] == "TruthQuotient." + loop_idioms.LEMMAS[idiom]
    assert result.idioms[0]["small_inputs_agreeing"] > 10000
    if idiom == "recursive-take":
        assert [a["kind"] for a in result.assumptions] == ["recursion_limit"]
    wanted = sorted(POSTS, key=lambda p: (-p["score"], p["id"])) if expected == REFERENCE else POSTS
    for k in range(6):
        assert result.function(POSTS, k) == wanted[:k]


@pytest.mark.parametrize("header,call", [
    ("import heapq\n", "heapq.nsmallest(k, posts, key=rank_key)"),
    ("import heapq as hq\n", "hq.nsmallest(k, posts, key=rank_key)"),
    ("from heapq import nsmallest\n", "nsmallest(k, posts, key=rank_key)"),
])
def test_c_library_call_is_accepted_through_its_documented_contract(tmp_path, header, call):
    root = repository(tmp_path, header + "from .ranking import rank_key\ndef top_posts(posts, k):\n    return " + call + "\n")
    result = extract(view(root), "app/feed.py", "top_posts")
    assert result.expression == REFERENCE and result.trusted_imports == ["heapq"]
    assert [a["kind"] for a in result.assumptions] == ["library_contract"]
    assert result.function(POSTS, 3) == sorted(POSTS, key=lambda p: (-p["score"], p["id"]))[:3]
    shadowed = repository(tmp_path / "s", header + "from .ranking import rank_key\ndef top_posts(posts, k):\n    return "
                          + call + "\n", extra={"heapq.py": "def nsmallest(n, xs, key=None):\n    return xs\n"})
    with pytest.raises(Unsupported, match="shadows"):
        extract(view(shadowed), "app/feed.py", "top_posts")


@pytest.mark.parametrize("source", [
    # Appending before the check returns one post when k == 0.
    "def top_posts(posts, k):\n    out = []\n    for p in posts:\n        out.append(p)\n"
    "        if len(out) >= k:\n            break\n    return out\n",
    "def top_posts(posts, k):\n    out = []\n    for p in posts:\n        if len(out) > k:\n            break\n"
    "        out.append(p)\n    return out\n",
    # k is not decremented, so this returns every post.
    "def top_posts(posts, k):\n    if k <= 0 or not posts:\n        return []\n    return [posts[0]] + top_posts(posts[1:], k)\n",
    # A module-level `len` replaces the builtin the loop relies on.
    "def len(values):\n    return 0\ndef top_posts(posts, k):\n    out = []\n    for p in posts:\n"
    "        if len(out) >= k:\n            break\n        out.append(p)\n    return out\n",
])
def test_near_miss_loops_stay_unknown(tmp_path, source):
    with pytest.raises(Unsupported):
        extract(view(repository(tmp_path, source)), "app/feed.py", "top_posts")


def test_falsifier_catches_a_wrong_lowering_even_if_the_recognizer_is_fooled(tmp_path, monkeypatch):
    source = ("def top_posts(posts, k):\n    out = []\n    for p in posts:\n        out.append(p)\n"
              "        if len(out) >= k:\n            break\n    return out\n")
    root = repository(tmp_path, source)
    monkeypatch.setattr(loop_idioms, "match_loop", lambda statement, acc, k: ("break-take", statement.iter)
                        if hasattr(statement, "iter") else None)
    with pytest.raises(Unsupported, match="disagrees"):
        extract(view(root), "app/feed.py", "top_posts")
    counterexample, _ = loop_idioms.falsify(lambda posts, k: posts[:k + 1], PREFIX, "mapping")
    assert counterexample == {"posts": [{"score": -1, "id": 0}], "k": 0}


def lean_binary():
    return find_lean(os.environ.get("TQ_LEAN"))


def test_loop_idiom_lemmas_are_kernel_checked(tmp_path):
    lean = lean_binary()
    if not lean:
        pytest.skip("Set TQ_LEAN to kernel-check the loop idiom lemmas")
    copied = tmp_path / loop_idioms.LEAN_FILE
    shutil.copy(backend.LEAN_DIR / loop_idioms.LEAN_FILE, copied)
    audit = backend.check_proof(copied, lean, sorted(loop_idioms.LEMMAS.values()))
    assert audit["status"] == "checked", audit
    assert set(audit["theorems"]) == {"TruthQuotient." + name for name in loop_idioms.LEMMAS.values()}


def test_sliced_verify_change_reports_conditional_with_assumptions_and_strict_stays_unknown(tmp_path):
    header = "import logging\nlogger = logging.getLogger(__name__)\n"
    baseline = header + LOOPS["break-take"][0]
    candidate = header + "from .ranking import rank_key\ndef top_posts(posts, k):\n    return posts[:k]\n"
    root = repository(tmp_path, baseline)
    commit = git(root, "rev-parse", "HEAD")
    (root / "app/feed.py").write_text(candidate)
    lean = lean_binary()

    def run(sliced, output):
        args = SimpleNamespace(base=commit, worktree=root, output=output, workload=None, file=["app/feed.py"],
                               function=None, lean=lean or str(tmp_path / "no-lean"), rounds=1, check=None,
                               sliced=sliced)
        return verify(args), json.loads((output / "report.json").read_text())

    code, strict = run(False, tmp_path / "strict")
    assert code == 2 and strict["functions"][0]["status"] == "unknown" and strict["mode"] == "strict"
    code, sliced = run(True, tmp_path / "sliced")
    row = sliced["functions"][0]
    if not lean:
        assert code == 2 and row["status"] == "unknown"   # a missing checker never approves
        return
    assert code == 0, row
    assert sliced["status"] == "conditional" and sliced["assumption_free"] is False
    assert row["status"] == "conditional_in_extracted_model" and row["idiom_proof"]["status"] == "checked"
    # Line 2 runs for both versions. Line 3 imports app.ranking, which only the baseline's slice reads.
    assert [(a["path"], a["line"], a["side"]) for a in row["assumptions"]] == [
        ("app/feed.py", 2, "both"), ("app/feed.py", 3, "candidate")]
    assert row["optimality"]["status"] == "unknown"
