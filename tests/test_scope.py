"""tq scope: local slices, global readers, concurrent changes and per-function certificate freshness."""
import json
from pathlib import Path
import random
import subprocess

import pytest

from tq.merkle import snapshot_worktree
from tq.scope import Index, check_certificate, main, module_names, scope

FILES = {
    "feed/__init__.py": "",
    "feed/ranking.py": "WEIGHT = 1\n\ndef rank_key(post):\n    return (-post['score'] * WEIGHT, post['id'])\n",
    "feed/posts.py": "from .ranking import rank_key\n\ndef top_posts(posts, k):\n    return sorted(posts, key=rank_key)[:k]\n",
    "feed/service.py": '''import json
from . import posts as P


class Base:
    def render(self, rows):
        return json.dumps(rows)


class Feed(Base):
    limit = 10

    def build(self, rows):
        return self.render(P.top_posts(rows, self.limit))

    def unrelated(self):
        return getattr(self, "x", None)


def handler(request):
    return Feed().build(request.rows)


def by_name(obj):
    return obj.render([])
''',
    "feed/registry.py": "from .ranking import rank_key\n\nHANDLERS = {'rank': rank_key}\n\ndef lookup(name):\n    return HANDLERS[name]\n",
    "feed/other.py": "def helper(x):\n    return x + 1\n",
    "tests/test_feed.py": "from feed.service import handler\n\ndef test_handler():\n    assert handler\n",
}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()


def commit(root, message="change"):
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", message)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path/"repo"
    for name, text in FILES.items():
        (root/name).parent.mkdir(parents=True, exist_ok=True)
        (root/name).write_text(text)
    git(root, "init", "-q", "-b", "main")
    commit(root, "init")
    return root


def index(root):
    return Index(root, list(snapshot_worktree(root).files))


def edit(root, name, old, new):
    text = (root/name).read_text()
    assert old in text
    (root/name).write_text(text.replace(old, new, 1))


def test_module_names_follow_packages_and_src_layouts():
    names = module_names(["src/app/__init__.py", "src/app/core.py", "scripts/run.py", "app2/x.py"])
    assert names == {"src/app/__init__.py": "app", "src/app/core.py": "app.core", "scripts/run.py": "run",
                     "app2/x.py": "x"}


def test_slice_reads_module_constants_and_ignores_comments_and_unrelated_files(repo):
    s = index(repo).slice("feed/posts.py::top_posts")
    assert set(s["members"]) == {"feed/posts.py::top_posts", "feed/ranking.py::rank_key", "feed/ranking.py::<module>"}
    edit(repo, "feed/posts.py", "def top_posts", "# a comment\n\n\ndef top_posts")
    edit(repo, "feed/other.py", "x + 1", "x + 2")
    assert index(repo).slice("feed/posts.py::top_posts")["hash"] == s["hash"]
    edit(repo, "feed/ranking.py", "WEIGHT = 1", "WEIGHT = 2")
    assert index(repo).slice("feed/posts.py::top_posts")["hash"] != s["hash"]


def test_submodule_alias_and_method_resolution_are_precise(repo):
    idx = index(repo)
    build = idx.slice("feed/service.py::Feed.build")["members"]
    # `from . import posts as P` then P.top_posts; self.render found on the base class; sibling not pulled in.
    assert "feed/posts.py::top_posts" in build and "feed/service.py::Base.render" in build
    assert "feed/service.py::Feed.unrelated" not in build
    handler = idx.slice("feed/service.py::handler")["members"]
    assert "feed/service.py::Feed.build" in handler and "feed/service.py::Feed.unrelated" not in handler


def test_unresolved_and_external_names_are_listed(repo):
    idx = index(repo)
    assert "dynamic access through getattr()" in idx.slice("feed/service.py::Feed.unrelated")["unresolved"]
    assert "json.dumps" in idx.slice("feed/service.py::Base.render")["external"]
    (repo/"feed/star.py").write_text("from feed.ranking import *\n\ndef f(p):\n    return rank_key(p)\n")
    assert any("star import" in u for u in index(repo).slice("feed/star.py::f")["unresolved"])


def test_global_scope_walks_readers_to_tests_and_stops_at_module_level_code(repo):
    readers = index(repo).callers("feed/ranking.py::rank_key", 25)
    assert readers["direct"] == ["feed/posts.py::top_posts", "feed/registry.py::<module>"]
    walked = {item["node"]: item["depth"] for item in readers["transitive"]}
    assert walked["tests/test_feed.py::test_handler"] == 4 and readers["test_count"] == 1
    assert readers["module_level"] == ["feed/registry.py::<module>"]
    assert "feed/registry.py::lookup" not in walked     # reads HANDLERS, but the walk stops at module code


def test_possible_callers_by_method_name_are_kept_apart(repo):
    idx = index(repo)
    possible = idx.possible_callers("feed/service.py::Base.render", 25)
    assert possible["sample"] == ["feed/service.py::by_name"]
    assert "feed/service.py::by_name" not in idx.callers("feed/service.py::Base.render", 25)["direct"]


def test_report_classifies_changes_and_reaches_indirect_readers(repo):
    edit(repo, "feed/ranking.py", "WEIGHT = 1", "WEIGHT = 3")
    edit(repo, "feed/other.py", "def helper(x):\n    return x + 1\n", "")
    (repo/"feed/new.py").write_text("def fresh():\n    return 1\n")
    (repo/"README.md").write_text("notes\n")
    report = scope(repo, "HEAD", None, 25)
    changes = {c["node"]: c for c in report["changes"]}
    assert changes["feed/ranking.py::<module>"]["change"] == "modified"
    assert changes["feed/other.py::helper"]["change"] == "removed"
    assert changes["feed/new.py::fresh"]["change"] == "added"
    module_change = changes["feed/ranking.py::<module>"]
    assert module_change["local"]["before_hash"] != module_change["local"]["after_hash"]
    assert "feed/ranking.py::rank_key" in {i["node"] for i in module_change["global"]["transitive"]}
    assert report["unmodeled_files"] == ["README.md"]
    assert report["indirectly_affected"]["count"] >= 4


def test_concurrent_worktree_and_upstream_edits_are_related_to_each_change(repo, tmp_path):
    git(repo, "worktree", "add", "-q", "-b", "colleague", str(tmp_path/"colleague"), "HEAD")
    edit(tmp_path/"colleague", "feed/service.py", "request.rows)", "request.rows[:5])")     # a reader, uncommitted
    git(repo, "branch", "upstream")
    git(repo, "worktree", "add", "-q", str(tmp_path/"up"), "upstream")
    edit(tmp_path/"up", "feed/ranking.py", "WEIGHT = 1", "WEIGHT = 5")                    # something we read
    commit(tmp_path/"up", "upstream change")
    edit(repo, "feed/posts.py", "[:k]", "[:k] or []")                                     # our change
    report = scope(repo, "HEAD", "upstream", 25)
    relations = {(o["source"].split()[0], o["relation"], o["node"]) for o in report["concurrent"]["overlaps"]}
    assert ("worktree", "edits code that reads this change", "feed/service.py::handler") in relations
    assert ("upstream", "edits code this change reads", "feed/ranking.py::<module>") in relations
    # The upstream branch's own worktree is also seen as a concurrent worktree.
    assert any(o["source"].startswith("worktree") and o["node"] == "feed/ranking.py::<module>"
               for o in report["concurrent"]["overlaps"])


def test_cli_writes_json_and_markdown(repo, tmp_path):
    edit(repo, "feed/posts.py", "[:k]", "[:k] or []")
    assert main(["--worktree", str(repo), "--output", str(tmp_path/"out")]) == 0
    text = (tmp_path/"out/report.md").read_text()
    assert "`feed/posts.py::top_posts` (modified function" in text and "test_handler" in text
    assert json.loads((tmp_path/"out/report.json").read_text())["schema"] == "tq-scope-v1"


def test_optimize_certificate_goes_stale_only_when_its_slice_changes(repo, tmp_path):
    from tq.optimize import HEAP_MIN_N, main as optimize
    edit(repo, "feed/ranking.py", "-post['score'] * WEIGHT", "-post['score']")
    commit(repo)
    rnd = random.Random(1)
    n = 2 * HEAP_MIN_N
    workload = {"cases": [{"posts": [{"score": rnd.randint(0, n), "id": i} for i in rnd.sample(range(5 * n), n)],
                           "k": 5}]}
    (tmp_path/"wl.json").write_text(json.dumps(workload))
    code = optimize(["--worktree", str(repo), "--file", "feed/posts.py", "--function", "top_posts", "--rule", "heap",
                     "--allow-slower", "--sliced", "--rounds", "1", "--workload", str(tmp_path/"wl.json"),
                     "--apply", "--into", str(tmp_path/"applied"), "--output", str(tmp_path/"out")])
    assert code == 0
    certificate = tmp_path/"out/check-record.json"   # heap rule: no Lean proof, so no certificate
    assert "feed/ranking.py::rank_key" in json.loads(certificate.read_text())["slice"]["members"]
    edit(tmp_path/"applied", "feed/other.py", "x + 1", "x + 2")
    assert check_certificate(certificate, None)["status"] == "current"
    edit(tmp_path/"applied", "feed/ranking.py", "post['id'])", "-post['id'])")
    stale = check_certificate(certificate, None)
    assert stale["status"] == "stale" and stale["reasons"] == ["feed/ranking.py::rank_key changed"]
    assert main(["--check-certificate", str(certificate)]) == 2
