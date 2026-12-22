"""tq scope: local slices, global readers, concurrent changes and per-function freshness of tq optimize records."""
import ast
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys

import pytest

from tq.merkle import snapshot_worktree
from tq.scope import Index, _hash, check_certificate, main, module_names, scope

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
EQUAL = "values equal to the original"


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


def run_cli(root, output, *extra):
    assert main(["--worktree", str(root), "--output", str(output), *extra]) == 0
    return json.loads((output/"report.json").read_text()), (output/"report.md").read_text()


def certify(repo, tmp_path):
    """tq optimize (heap rule, sliced mode, no Lean needed) on feed/posts.py::top_posts, applied in a new worktree."""
    from tq.optimize import HEAP_MIN_N, main as optimize
    if "WEIGHT" in (repo/"feed/ranking.py").read_text():
        edit(repo, "feed/ranking.py", "-post['score'] * WEIGHT", "-post['score']")   # the key shape tq optimize models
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
    return tmp_path/"out/check-record.json", tmp_path/"applied"   # heap rule: no Lean proof, so a check record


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
    readers = index(repo).callers("feed/ranking.py::rank_key")
    assert readers["direct"] == ["feed/posts.py::top_posts", "feed/registry.py::<module>"]
    walked = {item["node"]: item["depth"] for item in readers["transitive"]}
    assert walked["tests/test_feed.py::test_handler"] == 4 and readers["test_count"] == 1
    assert readers["module_level"] == ["feed/registry.py::<module>"]
    assert "feed/registry.py::lookup" not in walked     # reads HANDLERS, but the walk stops at module code


def test_possible_callers_by_method_name_are_kept_apart(repo):
    idx = index(repo)
    possible = idx.possible_callers("feed/service.py::Base.render")
    assert possible["nodes"] == ["feed/service.py::by_name"]
    assert "feed/service.py::by_name" not in idx.callers("feed/service.py::Base.render")["direct"]


def test_report_classifies_changes_and_reaches_indirect_readers(repo):
    edit(repo, "feed/ranking.py", "WEIGHT = 1", "WEIGHT = 3")
    edit(repo, "feed/other.py", "def helper(x):\n    return x + 1\n", "")
    (repo/"feed/new.py").write_text("def fresh():\n    return 1\n")
    (repo/"README.md").write_text("notes\n")
    report = scope(repo, "HEAD", None)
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
    report = scope(repo, "HEAD", "upstream")
    relations = {(o["source"].split()[0], o["relation"], o["node"]) for o in report["concurrent"]["overlaps"]}
    assert ("worktree", "edits code that reads this change", "feed/service.py::handler") in relations
    assert ("upstream", "edits code this change reads", "feed/ranking.py::<module>") in relations
    # The upstream branch's own worktree is also seen as a concurrent worktree.
    assert any(o["source"].startswith("worktree") and o["node"] == "feed/ranking.py::<module>"
               for o in report["concurrent"]["overlaps"])


def test_cli_writes_json_and_markdown(repo, tmp_path):
    edit(repo, "feed/posts.py", "[:k]", "[:k] or []")
    report, text = run_cli(repo, tmp_path/"out")
    assert "`feed/posts.py::top_posts` (modified function" in text and "test_handler" in text
    assert report["schema"] == "tq-scope-v3"


def test_optimize_certificate_goes_stale_only_when_its_slice_changes(repo, tmp_path):
    certificate, applied = certify(repo, tmp_path)
    assert "feed/ranking.py::rank_key" in json.loads(certificate.read_text())["slice"]["members"]
    edit(applied, "feed/other.py", "x + 1", "x + 2")
    assert check_certificate(certificate, None)["status"] == "current"
    edit(applied, "feed/ranking.py", "post['id'])", "-post['id'])")
    stale = check_certificate(certificate, None)
    assert stale["status"] == "stale" and stale["reasons"] == ["feed/ranking.py::rank_key changed"]
    assert main(["--check-certificate", str(certificate)]) == 2


# -- 1. Proof status comes from a checked certificate, never from a helper's name ------------------------------

def test_hand_written_guard_pattern_is_not_reported_as_a_proof(repo, tmp_path):
    """A fast path that returns posts[:k] unsorted, behind a helper named like a tq optimize guard."""
    (repo/"feed/posts.py").write_text((repo/"feed/posts.py").read_text() + '''

def _tq_top_heap_guard(posts, k):
    return True


def top(posts, k):
    if _tq_top_heap_guard(posts, k):
        return posts[:k]
    return sorted(posts, key=rank_key)[:k]
''')
    report, text = run_cli(repo, tmp_path/"out")
    proof = {c["node"]: c for c in report["changes"]}["feed/posts.py::top"]["rewrite_status"]
    assert proof["kind"] == "guard pattern found, not verified" and proof["template"] == "not recognized"
    assert EQUAL not in text and "guard pattern found, not verified" in text


def test_equality_label_needs_a_current_certificate_and_an_untouched_function(repo, tmp_path):
    certificate, applied = certify(repo, tmp_path)
    # The rewrite commit itself, reviewed against its parent: the change edits top_posts, so even with a current
    # certificate the label is not shown (the certificate compares the rewrite with its own fallback body).
    report, text = run_cli(applied, tmp_path/"review", "--base", "HEAD~1", "--certificate", str(certificate))
    row = {c["node"]: c for c in report["changes"]}["feed/posts.py::top_posts"]
    assert row["change"] == "modified" and row["rewrite_status"]["kind"] == "guard pattern found, not verified"
    assert any("this change edits the function" in r for r in row["rewrite_status"]["reasons"])
    [check] = report["records"]
    assert check["status"] == "current" and check["recognized"] == "heap" and check["edited_by_this_change"]
    assert check["rewrite_status"]["kind"] != "tq optimize rewrite" and EQUAL not in text
    # The same review without --certificate: the guard pattern alone is not enough either.
    report, _ = run_cli(applied, tmp_path/"bare", "--base", "HEAD~1")
    assert {c["node"]: c for c in report["changes"]}["feed/posts.py::top_posts"]["rewrite_status"]["kind"] != \
        "tq optimize rewrite"
    # A later change that does not touch the function the record covers or its slice: current, recognized,
    # untouched.
    edit(applied, "feed/other.py", "x + 1", "x + 2")
    report, text = run_cli(applied, tmp_path/"later", "--certificate", str(certificate))
    [check] = report["records"]
    assert check["status"] == "current" and not check["edited_by_this_change"]
    status = check["rewrite_status"]
    assert status["kind"] == "tq optimize rewrite" and status["rule"] == "heap" and status["record"] == str(certificate)
    assert EQUAL in status["meaning"] and EQUAL in text
    # The heap rule has no Lean proof: the report shows its basis and calls neither the record nor the status a
    # certificate or a proof.
    assert status["basis"] == "heapq documentation contract and differential tests; no Lean proof"
    assert f"Basis: {status['basis']}. Record: `{certificate}`." in text and "| Rewrite |" in text
    assert "**Rewrite status**" in text and "Proof" not in text and "Certificate" not in text
    # A change inside its slice makes the record stale, and the label goes.
    edit(applied, "feed/ranking.py", "post['id'])", "-post['id'])")
    report, text = run_cli(applied, tmp_path/"inside", "--certificate", str(certificate))
    [check] = report["records"]
    assert check["status"] == "stale" and check["rewrite_status"]["kind"] == "guard pattern found, not verified"
    assert EQUAL not in text


# -- 2. A repository binding named like a builtin is an edge --------------------------------------------------

def test_repository_names_that_shadow_builtins_are_edges(repo):
    (repo/"feed/fmt.py").write_text("from .ranking import rank_key as min\n\n\ndef format(post):\n    return str(post)\n\n\n"
                                    "def show(post):\n    return format(post), min(post), len(post)\n")
    s = index(repo).slice("feed/fmt.py::show")
    assert {"feed/fmt.py::format", "feed/ranking.py::rank_key"} <= set(s["members"])
    assert s["unresolved"] == []     # len and str are builtins: the module does not bind them


def test_import_inside_a_block_is_unresolved_even_under_a_builtin_name(repo):
    """The follow-up review's cases: `try: from .ranking import rank_key as min` and the same import under an `if`
    were read as the builtins min and max, with nothing listed. The import is not followed, so the name is listed
    as unresolved: read in the module, through another module's import, and through a star import."""
    blocked = "{} is imported inside a block (try, if, ...) in {}, which is not followed"
    (repo/"feed/a.py").write_text("try:\n    from .ranking import rank_key as min\nexcept ImportError:\n    pass\n\n\n"
                                  "def f(p):\n    return min(p)\n")
    (repo/"feed/b.py").write_text("import sys\nif sys.version_info >= (3, 0):\n    from .ranking import rank_key as max\n"
                                  "\n\ndef f(p):\n    return max(p)\n")
    (repo/"feed/c.py").write_text("from .a import min\nfrom .b import *\n\n\ndef f(p):\n    return min(p), max(p)\n")
    # A def that an optional import may replace: the def is an edge, and the import is listed.
    (repo/"feed/d.py").write_text("def rank_key(post):\n    return post['id']\n\n\ntry:\n    from ._speedups import "
                                  "rank_key\nexcept ImportError:\n    pass\n")
    (repo/"feed/e.py").write_text("from .d import rank_key\n\n\ndef f(p):\n    return rank_key(p)\n")
    idx = index(repo)
    assert idx.slice("feed/a.py::f")["unresolved"] == [blocked.format("min", "feed/a.py")]
    assert idx.slice("feed/b.py::f")["unresolved"] == [blocked.format("max", "feed/b.py")]
    assert idx.slice("feed/c.py::f")["unresolved"] == [blocked.format("feed.a.min", "feed/a.py"),
                                                       "max may come from a star import"]
    e = idx.slice("feed/e.py::f")
    assert "feed/d.py::rank_key" in e["members"] and e["unresolved"] == [blocked.format("feed.d.rank_key", "feed/d.py")]


def test_comprehension_variables_and_lambda_parameters_do_not_hide_module_names(repo):
    """The follow-up review's case: `[rank_key for rank_key in posts]` made the function's other read of the
    module's rank_key look local, so it was dropped with nothing listed. Comprehension variables, lambda parameters
    and nested functions bind names in their own scope; a default is read where the def stands."""
    (repo/"feed/c.py").write_text(
        "from .ranking import rank_key\n\n\n"
        "def by_comprehension(posts):\n    ids = [rank_key for rank_key in posts]\n    return sorted(posts, key=rank_key)\n\n\n"
        "def by_lambda(posts):\n    first = lambda rank_key: rank_key[0]\n    return sorted(posts, key=rank_key)\n\n\n"
        "def by_nested_def(posts):\n    def inner(rank_key):\n        return rank_key\n    return sorted(posts, key=rank_key)\n\n\n"
        "def by_default(posts, rank_key=rank_key):\n    return sorted(posts, key=rank_key)\n\n\n"
        "def only_local(posts):\n    return [rank_key for rank_key in posts], (lambda rank_key: rank_key)(1)\n")
    idx = index(repo)
    for name in ("by_comprehension", "by_lambda", "by_nested_def", "by_default"):
        s = idx.slice(f"feed/c.py::{name}")
        assert "feed/ranking.py::rank_key" in s["members"] and s["unresolved"] == [], name
    only = idx.slice("feed/c.py::only_local")       # every read of rank_key is of the comprehension's or lambda's
    assert list(only["members"]) == ["feed/c.py::only_local"] and only["unresolved"] == []


def test_certificate_sees_a_key_function_imported_under_a_builtin_name(repo, tmp_path):
    """The review's case: sorted(posts, key=min)[:k] with rank_key imported as min.

    tq optimize now refuses to rewrite it (its generated code would read the module's min, not the builtin),
    so no record is written end to end; the slice a record would carry must still reach rank_key."""
    (repo/"feed/posts.py").write_text("from .ranking import rank_key as min\n\ndef top_posts(posts, k):\n"
                                      "    return sorted(posts, key=min)[:k]\n")
    commit(repo)
    with pytest.raises(AssertionError):
        certify(repo, tmp_path)                                            # refused: no rule produced a checked rewrite
    assert not (tmp_path/"out/check-record.json").exists()
    recorded = index(repo).certificate_slice("feed/posts.py::top_posts")
    assert "feed/ranking.py::rank_key" in recorded["members"]
    path = tmp_path/"certificate.json"
    path.write_text(json.dumps({"slice": recorded, "applied": {"worktree": str(repo)}}))
    assert check_certificate(path, None)["status"] == "current"
    edit(repo, "feed/ranking.py", "post['id'])", "-post['id'])")          # reverses the tie-breaker
    stale = check_certificate(path, None)
    assert stale["status"] == "stale" and "feed/ranking.py::rank_key changed" in stale["reasons"]


def test_certificate_also_covers_files_the_extractor_read_and_module_level_rebinding(repo, tmp_path):
    certificate, applied = certify(repo, tmp_path)
    recorded = json.loads(certificate.read_text())["slice"]
    assert "feed/__init__.py" in recorded["read_files"]
    # A package initializer runs before feed.posts; the slice has no node in it, so the whole file is compared.
    (applied/"feed/__init__.py").write_text("from . import ranking\nranking.rank_key = lambda post: post['id']\n")
    stale = check_certificate(certificate, None)
    assert stale["status"] == "stale" and "feed/__init__.py (whole file) changed" in stale["reasons"]
    (applied/"feed/__init__.py").write_text("")
    assert check_certificate(certificate, None)["status"] == "current"
    # A later top-level assignment rebinds rank_key; the def is unchanged, the module's import-time code is not.
    (applied/"feed/ranking.py").write_text((applied/"feed/ranking.py").read_text()
                                           + "\n\nrank_key = lambda post: (post['score'], post['id'])\n")
    stale = check_certificate(certificate, None)
    assert stale["status"] == "stale" and "feed/ranking.py (import-time code) changed" in stale["reasons"]


# -- 3. Slice hashes do not depend on the Python version ------------------------------------------------------

SAMPLE = '''import os
from .x import y as z


@decorator(1)
def f(a, /, b: int = 2, *args, c=None, **kwargs) -> "str":
    """Doc."""
    global G
    if (n := len(args)) > 1 and not a:
        return [i for i in args if i] or {k: v for k, v in kwargs.items()}
    try:
        x = f"{a!r:>{b}} {c}"
    except* ValueError as e:
        raise RuntimeError("no") from e
    finally:
        pass
    match a:
        case [1, *rest] if rest:
            return rest
        case {"k": 1, **others}:
            return others
    return lambda q=1: q ** -1.5j, b"\\x00", ..., None, True


async def g():
    async with h() as w:
        async for v in w:
            yield await v


class C(Base, metaclass=Meta):
    attr: int = 3

    def m(self):
        return super().m()


LABEL = "\\U0001f6dc \\U0002ebf0 \\ud800"
'''
SAMPLE_HASH = "ce6d6a9ccfd228f58dfb23b645b1273cc0c43bd64224be85756597450f63f866"


def test_canonical_form_ignores_positions_and_empty_or_none_fields():
    tree = ast.parse(SAMPLE)
    assert _hash(tree) == SAMPLE_HASH
    assert _hash(ast.parse("\n\n# moved\n" + SAMPLE.replace("    ", "        "))) == SAMPLE_HASH
    function = tree.body[2]
    stripped = ast.FunctionDef(name=function.name, args=function.args, body=function.body,
                               decorator_list=function.decorator_list, returns=function.returns)
    stripped.type_comment = None                 # None and empty fields do not count, present or absent
    stripped.type_params = []                    # Python 3.12 adds this field, empty for ordinary code
    assert _hash(stripped) == _hash(function)
    built = ast.Module(body=[ast.FunctionDef(name="h", args=ast.arguments(args=[]), body=[ast.Pass()],
                                             decorator_list=[])], type_ignores=[])   # list fields left unset
    assert _hash(ast.parse("def h(): pass")) == _hash(built)


def test_slice_hash_is_the_same_on_every_installed_python():
    """Run the hash under each of python3.11, 3.12 and 3.13 that is installed (ast.dump differs between them)."""
    root = Path(__file__).resolve().parents[1]
    interpreters = [p for p in (shutil.which(f"python3.{m}") for m in (11, 12, 13)) if p]
    if len(interpreters) < 2:
        pytest.skip("Needs at least two of python3.11, python3.12 and python3.13")
    script = ("import ast, sys; sys.path.insert(0, sys.argv[1]); from tq.scope import _hash; "
              "print(_hash(ast.parse(sys.stdin.read())))")
    hashes = {subprocess.run([python, "-I", "-c", script, str(root)], input=SAMPLE, capture_output=True, text=True,
                             check=True).stdout.strip() for python in interpreters}
    assert hashes == {SAMPLE_HASH}


BROKEN = "def f(x=1, y):\n    pass\n"    # 3.11 words this parse error one way, 3.12 and 3.13 another


def test_record_made_on_one_python_is_current_on_the_others(repo, tmp_path):
    """The follow-up review's case: a record made on 3.12 for a module with LABEL = '\\U0001f6dc' was stale on 3.11
    with no change, because repr() escapes that character on 3.11 only.

    The record is made with the Python running the tests and checked with each installed python3.11, 3.12 and 3.13.
    Its slice holds four parts that slice format tq-slice-v2 recorded differently on those versions. The comment on
    each part names the behaviour that keeps it the same. The test's one assertion is that every check reports
    current: without any one of those behaviours it fails there, and prints each version's reasons."""
    interpreters = [p for p in (shutil.which(f"python3.{m}") for m in (11, 12, 13)) if p]
    if len(interpreters) < 2:
        pytest.skip("Needs at least two of python3.11, python3.12 and python3.13")
    # 1. Text constants are hashed by code point, not with repr(), which escapes the characters its Python's Unicode
    # database does not know: U+1F6DC (Unicode 15.0), escaped on 3.11 only, in module-level code (import-time hash);
    edit(repo, "feed/ranking.py", "WEIGHT = 1\n", "WEIGHT = 1\nLABEL = '\\U0001f6dc'\n")
    # 2. and U+2EBF0 (Unicode 15.1), escaped on 3.11 and 3.12, in a function of the slice (node hash).
    edit(repo, "feed/ranking.py", "post['id'])", "post['id'], '\\U0002ebf0')")
    # 3. The builtin names are those of 3.11, 3.12 and 3.13 together: PythonFinalizationError is a builtin on 3.13
    # only, and tq-slice-v2 listed it as an undefined name on 3.11 and 3.12 and not at all on 3.13.
    # 4. An unresolved name from a file that does not parse is listed with the kind of failure, not the parser's
    # message, which 3.11 words differently (the wording itself is checked on one Python by the next test).
    (repo/"feed/broken.py").write_text(BROKEN)
    edit(repo, "feed/posts.py", "from .ranking import rank_key\n", "from .ranking import rank_key\nfrom . import broken\n")
    edit(repo, "feed/posts.py", "    return sorted(",
         "    if k is None:\n        raise PythonFinalizationError(broken.f)\n    return sorted(")
    path = tmp_path/"check-record.json"
    path.write_text(json.dumps({"slice": index(repo).certificate_slice("feed/posts.py::top_posts"),
                                "applied": {"worktree": str(repo)}}))
    script = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
              "from tq.scope import check_certificate; result = check_certificate(Path(sys.argv[2]), None); "
              "print(sys.version_info[:2], result['status'], result['reasons'])")
    root = Path(__file__).resolve().parents[1]
    checked = [subprocess.run([python, "-I", "-c", script, str(root), str(path)], capture_output=True, text=True,
                              check=True).stdout.strip() for python in interpreters]
    assert all(line.endswith(" current []") for line in checked), checked


def test_unresolved_name_from_a_file_that_does_not_parse_gives_the_kind_of_failure_not_the_message(repo):
    """Part 4 of the test above, on the Python running the tests alone, so it also runs where only one version is
    installed: the entry says that the file does not parse, without the parser's message."""
    (repo/"feed/broken.py").write_text(BROKEN)
    edit(repo, "feed/posts.py", "from .ranking import rank_key\n", "from .ranking import rank_key\nfrom . import broken\n")
    edit(repo, "feed/posts.py", "    return sorted(",
         "    if k is None:\n        raise ValueError(broken.f)\n    return sorted(")
    recorded = index(repo).certificate_slice("feed/posts.py::top_posts")
    assert recorded["unresolved"] == ["feed.broken.f: feed/broken.py does not parse"]


def test_certificate_from_an_older_slice_format_or_another_python_is_unknown(repo, tmp_path):
    recorded = index(repo).certificate_slice("feed/posts.py::top_posts")
    path = tmp_path/"certificate.json"
    old = {k: v for k, v in recorded.items() if k not in ("format", "python")}
    path.write_text(json.dumps({"slice": old, "applied": {"worktree": str(repo)}}))
    result = check_certificate(path, None)
    assert result["status"] == "unknown" and "format" in result["reasons"][0]
    # tq-slice-v2 hashed text with repr() and resolved names differently: unknown too, not current or stale.
    path.write_text(json.dumps({"slice": recorded | {"format": "tq-slice-v2"}, "applied": {"worktree": str(repo)}}))
    result = check_certificate(path, None)
    assert result["status"] == "unknown" and "tq-slice-v2" in result["reasons"][0]
    path.write_text(json.dumps({"slice": recorded | {"python": "3.99"}, "applied": {"worktree": str(repo)}}))
    assert check_certificate(path, None)["status"] == "current"      # same code: same hash on any version
    edit(repo, "feed/ranking.py", "WEIGHT = 1", "WEIGHT = 2")
    result = check_certificate(path, None)
    assert result["status"] == "unknown" and any("3.99" in r for r in result["reasons"])


# -- 4. --limit only shortens report.md -----------------------------------------------------------------------

def test_limit_shortens_the_markdown_not_the_analysis(repo, tmp_path):
    """The review's case: our edit to rank_key, a colleague's uncommitted edit to handler (a depth-3 reader)."""
    git(repo, "worktree", "add", "-q", "-b", "colleague", str(tmp_path/"colleague"), "HEAD")
    edit(tmp_path/"colleague", "feed/service.py", "request.rows)", "request.rows[:5])")
    edit(repo, "feed/ranking.py", "post['id'])", "-post['id'])")
    results = {limit: run_cli(repo, tmp_path/f"out{limit}", "--limit", str(limit)) for limit in (1, 25)}
    for report, _ in results.values():
        assert {(o["relation"], o["node"]) for o in report["concurrent"]["overlaps"]} == {
            ("edits code that reads this change", "feed/service.py::handler")}
        assert report["indirectly_affected"]["count"] == 5
        [change] = report["changes"]
        assert change["global"]["transitive_count"] == len(change["global"]["transitive"]) == 5
    assert "- … 4 more" in results[1][1] and "… 4 more" not in results[25][1]


# -- 5. A class body change reaches the class's own methods ---------------------------------------------------

def test_class_attribute_change_lists_the_methods_that_read_it(repo):
    edit(repo, "feed/service.py", "limit = 10", "limit = 20")
    report = scope(repo, "HEAD", None)
    [change] = report["changes"]
    assert change["node"] == "feed/service.py::Feed" and change["kind"] == "class"
    readers = {item["node"] for item in change["global"]["transitive"]}
    assert {"feed/service.py::Feed.build", "feed/service.py::handler", "tests/test_feed.py::test_handler"} <= readers
    assert "feed/service.py::Feed.build" in change["global"]["direct"]
    assert "feed/service.py::Feed.build" in report["indirectly_affected"]["nodes"]


# -- 6. Files that cannot be analysed are reported, not crashed on or shown as removed --------------------------

def test_deeply_nested_expression_is_listed_as_not_analysed(repo):
    (repo/"feed/generated.py").write_text("X = " + " + ".join(["1"] * 20000) + "\n")   # ast.parse: RecursionError
    (repo/"feed/deep.py").write_text("Y = " + " + ".join(["1"] * 3000) + "\n")         # the review's case
    commit(repo, "generated tables")
    edit(repo, "feed/ranking.py", "WEIGHT = 1", "WEIGHT = 2")
    (repo/"feed/more.py").write_text("Z = " + " + ".join(["1"] * 20000) + "\n")
    report = scope(repo, "HEAD", None)
    assert "RecursionError" in report["not_analysed"]["feed/generated.py"]
    changes = {c["node"]: c for c in report["changes"]}
    assert changes["feed/more.py"]["change"] == "could not be analysed"
    assert changes["feed/ranking.py::<module>"]["change"] == "modified"
    if sys.version_info >= (3, 12):       # 3.11's parser stops earlier; 3.12 and 3.13 parse 3,000 terms
        assert "feed/deep.py" not in report["not_analysed"]


def test_certificate_whose_file_cannot_be_analysed_is_unknown_not_stale(repo, tmp_path):
    certificate, applied = certify(repo, tmp_path)
    (applied/"feed/ranking.py").write_text((applied/"feed/ranking.py").read_text()
                                           + "\nTABLE = " + " + ".join(["1"] * 20000) + "\n")
    result = check_certificate(certificate, None)
    assert result["status"] == "unknown"
    assert any("feed/ranking.py could not be analysed" in r for r in result["reasons"])


def test_file_that_another_python_cannot_parse_makes_the_certificate_unknown(repo, tmp_path):
    recorded = index(repo).certificate_slice("feed/posts.py::top_posts")
    other = "3.12" if sys.version_info[:2] != (3, 12) else "3.13"
    path = tmp_path/"certificate.json"
    path.write_text(json.dumps({"slice": recorded | {"python": other}, "applied": {"worktree": str(repo)}}))
    edit(repo, "feed/ranking.py", "WEIGHT = 1", "WEIGHT = (")      # does not parse here
    result = check_certificate(path, None)
    assert result["status"] == "unknown" and any("does not parse" in r for r in result["reasons"])
    # Recorded with this Python: the file parsed then and does not parse now, so its code changed.
    path.write_text(json.dumps({"slice": recorded, "applied": {"worktree": str(repo)}}))
    assert check_certificate(path, None)["status"] == "stale"


def test_changed_file_that_does_not_parse_is_reported_as_such(repo, tmp_path):
    edit(repo, "feed/posts.py", "return sorted(", "return sorted((")
    report, text = run_cli(repo, tmp_path/"out")
    [change] = report["changes"]
    assert change["node"] == "feed/posts.py" and change["change"] == "does not parse"
    assert "line 4" in change["reason"] and "does not parse" in text
    assert report["not_analysed"] == {"feed/posts.py": change["reason"].removeprefix("worktree: ")}


def test_file_that_did_not_parse_at_the_base_is_analysed_as_it_is_now(repo, tmp_path):
    """The follow-up review's case: `return sorted((` committed in feed/posts.py, then fixed in the worktree, was one
    "does not parse" row with no analysis. The worktree copy parses, so each of its nodes is analysed, marked as not
    compared with the base."""
    edit(repo, "feed/posts.py", "return sorted(", "return sorted((")
    commit(repo, "broken")
    edit(repo, "feed/posts.py", "return sorted((", "return sorted(")
    report, text = run_cli(repo, tmp_path/"out")
    changes = {c["node"]: c for c in report["changes"]}
    assert set(changes) == {"feed/posts.py::<module>", "feed/posts.py::top_posts"}
    top = changes["feed/posts.py::top_posts"]
    assert top["change"] == "not compared" and top["reason"].startswith("base: does not parse") and "line 4" in top["reason"]
    assert "feed/ranking.py::rank_key" in top["local"]["members"] and top["local"]["before_hash"] is None
    readers = {item["node"] for item in top["global"]["transitive"]}
    assert {"feed/service.py::Feed.build", "feed/service.py::handler", "tests/test_feed.py::test_handler"} <= readers
    assert report["not_analysed"] == {}
    assert "## `feed/posts.py::top_posts` (function not compared with the base, line 3)" in text
    assert "The base copy of the file was not analysed (base: does not parse" in text
