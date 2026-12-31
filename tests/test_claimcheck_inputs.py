"""Claim Check input generation: concrete paths, the fixture folder (its second copy, checks in flight), dict keys and
TypedDicts, keyword-only fields, abstract and generic bases, classes named in annotations, strings a pattern matches
(and the time trying a pattern takes), usage through helpers, objects built from usage (what only a class defines, an
attribute the code handles itself), each copy's own working folder, inference kept per function, files the
checker's tree walks, or Python itself, cannot finish, and the more ordinary input a counterexample is shown on.

Each fix has a pair of versions that only inputs of the new kind reach: an equivalent pair, where the check must
find no difference after running the changed lines, and a differing one, where it must find a counterexample whose
repro script runs on its own."""
import ast
import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import time

import pytest

if sys.version_info < (3, 12):
    pytest.skip("Claim Check needs Python 3.12 or later (it uses sys.monitoring)", allow_module_level=True)

pytest.importorskip("hypothesis")

from tq.claimcheck import child, engine, fixture, infer, ordinary, repro, sandbox, strategies   # noqa: E402
from tq.claimcheck.runtime import OneShot   # noqa: E402
from tq.claimcheck.slicer import DictTree   # noqa: E402

BUDGET = {"max_examples": 150, "seconds": 5}


def check(old, new, name, path="m.py", extra=None, **kwargs):
    old_files = {path: textwrap.dedent(old), **(extra or {})}
    new_files = {path: textwrap.dedent(new), **(extra or {})}
    results = engine.check_file(DictTree(old_files), DictTree(new_files), path, budget=BUDGET, **kwargs)
    return {r.get("qualname"): r for r in results}[name]


def swap(text, old, new):
    """`text` with `old` replaced by `new` (which must be there)."""
    assert old in text, old
    return text.replace(old, new)


def reached(result):
    """Whether compared inputs ran changed lines of both versions."""
    coverage = result.get("coverage") or {}
    return bool(coverage) and all(entry["reached"] > 0 for entry in coverage.values())


def no_difference(result):
    assert result["status"] == "no_difference", result.get("reason") or result.get("counterexample")
    assert reached(result) and result["counts"]["old_returned"] > 0, result


def run_repro(result, tmp_path, env=None, name="repro.py", cwd=None):
    """The counterexample's repro script, run on its own with this Python (from `cwd`, default this process's
    working folder): (exit status, output)."""
    script = tmp_path / name
    script.write_text(result["repro"]["script"])
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=180,
                         env=dict(os.environ, **(env or {})), cwd=cwd)
    return run.returncode, run.stdout + run.stderr


def counterexample(result, tmp_path, env=None):
    assert result["status"] == "counterexample", result.get("reason")
    assert result["repro"]["reproduced"], result["repro"]["runs"]
    code, out = run_repro(result, tmp_path, env)
    assert code == 1 and "the versions differ" in out, out
    return result["counterexample"], out


def spec_of(source, name, method=False):
    tree = ast.parse(textwrap.dedent(source))
    context = infer.Context("m", tree)
    node = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)
    return {p["name"]: p["spec"] for p in infer.function_params(node, context, method=method)}


def draws(strategy, count=200):
    """Values a strategy gives, in a fixed order."""
    from hypothesis import HealthCheck, Verbosity, given, settings
    seen = []

    @settings(max_examples=count, database=None, derandomize=True, deadline=None, suppress_health_check=list(HealthCheck),
              verbosity=Verbosity.quiet)
    @given(strategy)
    def collect(value):
        seen.append(value)
    collect()
    return seen


# -- 1. concrete paths ---------------------------------------------------------------------------

PATH_OLD = """
    from pathlib import Path

    def describe(p: Path) -> str:
        if p.exists():
            return "found " + p.name
        return "missing " + p.name
    """


def test_path_hints_get_concrete_paths_rendered_as_pathlib_path():
    import pathlib
    specs = spec_of("""
        import os
        from os import PathLike
        from pathlib import Path, PurePath
        def f(a: Path, b: os.PathLike, c: "os.PathLike[str]", d: PathLike[str], e: PurePath): ...
        """, "f")
    assert all(spec == {"t": "path"} for spec in specs.values()), specs
    values = draws(strategies.build({"t": "path"}, {"ints": [], "floats": [], "strs": []}), 50)
    assert values and all(type(v) is type(pathlib.Path("x")) for v in values)
    assert child.to_src(pathlib.Path("a/b")) == "pathlib.Path('a/b')"
    assert child.to_src([pathlib.Path("/x y")]) == "[pathlib.Path('/x y')]"
    assert child.to_src(pathlib.PurePosixPath("a")) == "pathlib.PurePosixPath('a')"
    assert child.unusual(pathlib.Path("a\x00b")) == {"control character"}


def test_concrete_paths_reach_filesystem_queries_equivalent_pair():
    # With pure paths (no exists()) the old version raised on every input.
    new = """
        from pathlib import Path

        def describe(p: Path) -> str:
            state = "found" if p.exists() else "missing"
            return f"{state} {p.name}"
        """
    no_difference(check(PATH_OLD, new, "describe"))


def test_concrete_paths_reach_filesystem_queries_differing_pair(tmp_path):
    new = swap(PATH_OLD, '"missing " + p.name', '"missing: " + p.name')
    found, out = counterexample(check(PATH_OLD, new, "describe"), tmp_path)
    assert "pathlib.Path(" in found["call"] and "pathlib.Path(" in found["input"]["args"][0]


# -- 2. keys of dicts hinted as plain dicts ------------------------------------------------------

DICT_OLD = """
    def label(record: dict) -> str:
        if "title" in record:
            return "titled " + str(record["title"])
        return "untitled"
    """


def test_hinted_plain_dicts_get_the_keys_the_body_reads():
    specs = spec_of("""
        from typing import Any, Mapping, Dict, Optional
        import typing, collections
        def f(a: dict, b: dict[str, Any], c: Mapping[str, Any], d: typing.Dict, e: Optional[dict], g: dict[int, str],
              h: collections.Counter, i: dict[Any, int]):
            return "k" in a, a.get("j"), b["x"], c.get("y"), d["z"], e["w"], g[1], h["n"], i["q"]
        """, "f")
    assert specs["a"]["keys"] == ["j", "k"] and specs["b"]["keys"] == ["x"] and specs["c"]["keys"] == ["y"]
    assert specs["d"]["keys"] == ["z"] and specs["e"]["of"][1]["keys"] == ["w"] and specs["i"]["keys"] == ["q"]
    assert "keys" not in specs["g"] and "keys" not in specs["h"]      # int keys; a Counter is built its own way
    # An unhinted dict keeps what usage inference gave it before (x["k"] and x.get("k"), not "k" in x).
    assert spec_of("def f(d):\n    return 'a' in d, d['b']\n", "f")["d"]["keys"] == ["b"]


def test_dicts_without_the_keys_are_still_generated():
    spec = spec_of(DICT_OLD, "label")["record"]
    assert spec["keys"] == ["title"]
    values = draws(strategies.build(spec, {"ints": [], "floats": [], "strs": []}), 150)
    assert any("title" in v for v in values) and any("title" not in v for v in values)
    assert all(isinstance(v, dict) and all(isinstance(k, str) for k in v) for v in values)


def test_values_of_the_keys_follow_the_hint_or_are_text_and_scalars_first():
    specs = spec_of("""
        from typing import Any
        def f(a: dict, b: dict[str, int], c: dict[str, Any]):
            return a["x"], b["y"], c["z"]
        """, "f")
    assert specs["a"]["v"] == specs["c"]["v"] == {"t": "scalar"} and specs["b"]["v"] == {"t": "int"}
    seeds = {"ints": [], "floats": [], "strs": []}
    first = [d["x"] for d in draws(strategies.build(specs["a"], seeds), 300) if "x" in d]
    assert sum(isinstance(v, str) for v in first) > len(first) / 4
    assert all(v is None or isinstance(v, (str, bool, int, float)) for v in first)
    later = [d["x"] for d in draws(strategies.build(specs["a"], seeds, edge=True), 300) if "x" in d]
    assert any(isinstance(v, (list, dict)) for v in later)   # any value, later in the search (the edge phase)
    hinted = [d["y"] for d in draws(strategies.build(specs["b"], seeds), 100) if "y" in d]
    assert hinted and all(type(v) is int for v in hinted)


def test_dict_keys_reach_the_changed_lines_equivalent_pair():
    new = """
        def label(record: dict) -> str:
            if "title" not in record:
                return "untitled"
            return f"titled {record['title']}"
        """
    no_difference(check(DICT_OLD, new, "label"))


def test_dict_keys_reach_the_changed_lines_differing_pair(tmp_path):
    new = swap(DICT_OLD, '"titled " +', '"titled: " +')
    found, _ = counterexample(check(DICT_OLD, new, "label"), tmp_path)
    assert "'title'" in found["call"]


TYPED_OLD = """
    from typing import NotRequired, Required, TypedDict

    class Dated(TypedDict, total=False):
        year: int

    class Movie(Dated):
        title: str
        rating: NotRequired[float]

    class Draft(TypedDict, total=False):
        title: Required["str"]
        notes: list[str]

    def label(record: Movie) -> str:
        if "title" in record:
            return "titled " + str(record["title"]).strip()
        return "untitled"

    def draft(record: Draft) -> str:
        return str(record["title"]).strip() + "".join(record.get("notes", []))
    """


def test_typed_dicts_get_each_fields_type_and_its_required_keys():
    movie, draft = spec_of(TYPED_OLD, "label")["record"], spec_of(TYPED_OLD, "draft")["record"]
    assert movie["fields"] == {"year": {"t": "int"}, "title": {"t": "str"}, "rating": {"t": "float"}}
    assert movie["required"] == ["title"] and draft["required"] == ["title"]
    assert draft["fields"] == {"title": {"t": "str"}, "notes": {"t": "list", "of": {"t": "str"}}}
    seeds = {"ints": [], "floats": [], "strs": []}
    values = draws(strategies.build(movie, seeds), 150)
    assert all(isinstance(v["title"], str) and set(v) <= {"year", "title", "rating"} for v in values)
    assert all(type(v.get("year", 0)) is int and list(v) == [k for k in movie["fields"] if k in v] for v in values)
    assert any(set(v) == {"title"} for v in values) and any(set(v) == {"year", "title", "rating"} for v in values)
    notes = [v["notes"] for v in draws(strategies.build(draft, seeds), 150) if "notes" in v]
    assert notes and all(isinstance(n, list) and all(isinstance(i, str) for i in n) for n in notes)


def test_typed_dict_fields_reach_the_changed_lines_equivalent_pair():
    # str() of a field declared str changes nothing for any value of that type.
    new = swap(swap(TYPED_OLD, 'return "titled " + str(record["title"]).strip()', 'return "titled " + record["title"].strip()'),
               'return str(record["title"]).strip()', 'return record["title"].strip()')
    no_difference(check(TYPED_OLD, new, "label"))
    no_difference(check(TYPED_OLD, new, "draft"))


def test_typed_dict_fields_reach_the_changed_lines_differing_pair(tmp_path):
    new = swap(TYPED_OLD, '"".join(record.get("notes", []))', '" ".join(record.get("notes", []))')
    found, _ = counterexample(check(TYPED_OLD, new, "draft"), tmp_path)
    assert "'notes'" in found["call"]


# -- 3. the fixture folder ---------------------------------------------------------------------


def missing_home():
    """The home folder the fixture folder goes under for this user (fixture.location: ~/.cache/claimcheck for any user
    but root, unless $XDG_CACHE_HOME names another place) when there is none, as for `nobody`, whose home is
    /nonexistent; else None."""
    if os.geteuid() == 0 or os.path.isabs(os.environ.get("XDG_CACHE_HOME") or ""):
        return None
    home = os.path.expanduser("~")
    return None if os.path.isabs(home) and home != "/" and os.path.isdir(home) else home


MISSING_HOME = missing_home()
# The tests that need the fixture folder made.  CI's unprivileged step runs as a user with a home folder (where
# TQ_FAIL_ON_SKIP=1 turns a skip into a failure); without one there is nowhere to make it, and they say so.
needs_fixture = pytest.mark.skipif(
    MISSING_HOME is not None,
    reason=f"the fixture folder goes under the home folder for any user but root, and this user's home folder, "
           f"{MISSING_HOME}, does not exist: run with HOME set to a folder of this user's own")

FOLDER_OLD = """
    import os

    def count_text_files(directory: str) -> int:
        names = os.listdir(directory)
        return len([n for n in names if n.endswith(".txt")])
    """


def test_path_like_names_are_marked_and_offered_the_fixture():
    specs = spec_of("""
        from typing import Optional, Union
        import os
        def f(path, directory: str, root=None, file_path: Optional[str] = None, src: Union[str, os.PathLike] = "",
              output_dir: str = ".", name: str = "", count: int = 0, base_path=None, filename=""): ...
        """, "f")
    assert specs["path"] == {"t": "str", "pathlike": True}
    assert specs["directory"] == {"t": "str", "pathlike": True}
    assert specs["root"]["of"][1] == {"t": "any", "pathlike": True}
    assert specs["file_path"]["of"][1] == {"t": "str", "pathlike": True}
    assert specs["src"]["of"] == [{"t": "str", "pathlike": True}, {"t": "path"}]
    assert specs["output_dir"] == {"t": "str", "pathlike": True} and specs["filename"] == {"t": "str", "pathlike": True}
    assert specs["name"] == {"t": "str"} and specs["count"] == {"t": "int"}
    seeds = {"ints": [], "floats": [], "strs": [], "paths": ["/r", "/r/a.txt", "/r/sub"]}
    values = draws(strategies.build(specs["directory"], seeds), 150)
    assert "/r" in values and {"/r/a.txt", "/r/sub"} & set(values) and any(v not in seeds["paths"] for v in values)
    import pathlib
    as_paths = draws(strategies.build({"t": "path"}, seeds), 150)
    assert pathlib.Path("/r") in as_paths and all(isinstance(v, pathlib.Path) for v in as_paths)
    # Without the folder on offer (no "paths" seed: an unsandboxed check) the strategy is the usual one.
    plain = {"ints": [], "floats": [], "strs": []}
    assert strategies.extended(strategies.texts(plain), specs["directory"], plain) is not None
    assert not any(v.startswith("/r") for v in draws(strategies.build(specs["directory"], plain), 100))


@needs_fixture
def test_fixture_folder_is_fixed_and_outside_private_temporary_folders(tmp_path):
    root = fixture.ensure()
    assert root is not None and fixture.intact(root, owner=os.geteuid())
    assert not fixture.under_private_temp(root) and fixture.location() == root
    assert root == (os.path.join("/var/cache/claimcheck", fixture.NAME) if os.geteuid() == 0 else root)
    offered = fixture.offered(root)
    assert offered[0] == root and len(offered) == len(fixture.TREE)
    rel = {p[len(root) + 1:] for p in offered[1:]}
    assert {".hidden", "empty.txt", "empty", "sub/nested.txt", "sub/inner/deep.json"} <= rel
    assert {os.path.splitext(r)[1] for r in rel} >= {".txt", ".json", ".csv", ".py", ".md", ".log", ".yaml"}
    assert os.path.getsize(os.path.join(root, "empty.txt")) == 0 and os.listdir(os.path.join(root, "empty")) == []
    # The same tree wherever it is made: names, contents, modes and times.
    def listing(base):
        out = []
        for dirpath, dirnames, filenames in os.walk(base):
            for name in sorted(dirnames + filenames):
                full = os.path.join(dirpath, name)
                info = os.lstat(full)
                content = open(full, "rb").read() if stat.S_ISREG(info.st_mode) else None
                out.append((os.path.relpath(full, base), stat.S_IMODE(info.st_mode), info.st_mtime_ns, content))
        info = os.lstat(base)
        return sorted(out), stat.S_IMODE(info.st_mode), info.st_mtime_ns
    other = fixture.build_at(str(tmp_path / "a" / fixture.NAME), public=False)
    assert listing(other) == listing(root)
    # A damaged copy is mended in place.
    os.chmod(other, 0o755)
    os.chmod(os.path.join(other, "notes.txt"), 0o644)
    with open(os.path.join(other, "notes.txt"), "a") as handle:
        handle.write("changed")
    assert not fixture.intact(other)
    fixture.build_at(other, public=False)
    assert listing(other) == listing(root)
    # Never under a folder the sandbox may see as its own.
    temporary = fixture.PRIVATE_TEMP
    for folder in (os.path.join(temporary[0], "x"), temporary[1], os.path.join(temporary[2], "y")):
        assert fixture.under_private_temp(folder)
    for folder in ("/var/cache/claimcheck", "/srv/someone/.cache/claimcheck", temporary[0] + "foo"):
        assert not fixture.under_private_temp(folder)


def test_fixture_location_refuses_private_temporary_folders(monkeypatch):
    for folder in fixture.PRIVATE_TEMP:
        monkeypatch.setenv("XDG_CACHE_HOME", os.path.join(folder, "somewhere"))
        assert fixture.location(uid=1000) is None
    monkeypatch.setenv("XDG_CACHE_HOME", "relative/cache")       # not absolute: the home folder's .cache instead
    monkeypatch.setenv("HOME", "/srv/someone")
    assert fixture.location(uid=1000) == "/srv/someone/.cache/claimcheck/" + fixture.NAME
    monkeypatch.setenv("XDG_CACHE_HOME", "/srv/someone/cache")
    assert fixture.location(uid=1000) == "/srv/someone/cache/claimcheck/" + fixture.NAME
    assert fixture.location(uid=0) == "/var/cache/claimcheck/" + fixture.NAME


def test_a_repro_script_makes_the_fixture_only_where_the_checker_keeps_it(tmp_path, monkeypatch):
    import tempfile
    standard = str(tmp_path / "cache" / "claimcheck" / fixture.NAME)
    monkeypatch.setattr(fixture, "location", lambda uid=None: standard)
    os.mkdir(tmp_path / "temporary")
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "temporary"))
    root, note = fixture.for_script(standard)          # missing where this user's checker keeps it: made there
    assert root == standard and fixture.intact(standard) and "made the checker's fixture folder" in note
    assert fixture.for_script(standard) == (standard, None)
    # Another place (a script made by another user or on another machine): nothing is made there, and the
    # script gets a copy of its own in the temporary folder.
    other = str(tmp_path / "other" / "claimcheck" / fixture.NAME)
    root, note = fixture.for_script(other)
    assert not os.path.exists(tmp_path / "other")
    assert root.startswith(str(tmp_path / "temporary")) and fixture.intact(root) and "made it at" in note
    moved = fixture.moved({"args": [repr(other + "/notes.txt")], "kwargs": {"d": repr(other)}, "self": None}, other, root)
    assert moved == {"args": [repr(root + "/notes.txt")], "kwargs": {"d": repr(root)}, "self": None}


WRITES = """
import json, os, sys
root = sys.argv[1]
attempts = {
    "create": lambda: open(os.path.join(root, "new.txt"), "w").close(),
    "append": lambda: open(os.path.join(root, "notes.txt"), "a").close(),
    "remove": lambda: os.remove(os.path.join(root, "notes.txt")),
    "rename": lambda: os.rename(os.path.join(root, "notes.txt"), os.path.join(root, "moved.txt")),
    "rename root": lambda: os.rename(root, root + ".moved"),
    "mkdir": lambda: os.mkdir(os.path.join(root, "made")),
    "rmdir": lambda: os.rmdir(os.path.join(root, "empty")),
    "chmod": lambda: os.chmod(os.path.join(root, "notes.txt"), 0o666),
    "utime": lambda: os.utime(os.path.join(root, "notes.txt"), (0, 0)),
    "symlink": lambda: os.symlink("/", os.path.join(root, "link")),
    "setxattr": lambda: os.setxattr(os.path.join(root, "notes.txt"), "user.claimcheck", b"1"),
    "removexattr": lambda: os.removexattr(root, "user.claimcheck"),
}
done = []
for name, attempt in attempts.items():
    try:
        attempt()
        done.append(name)
    except (OSError, ValueError):
        pass
print(json.dumps(done))
"""
HOOKED = "import sys; sys.path.insert(0, {root!r}); from tq.claimcheck import child; sys.addaudithook(child.audit)\n"


@needs_fixture
def test_fixture_folder_cannot_be_changed_from_the_sandbox():
    root = fixture.ensure()
    assert root is not None
    hooked = HOOKED.format(root=sandbox.ROOT) + WRITES
    runs = [hooked]
    if os.geteuid() == 0:
        # As root the sandbox runs the code as `nobody`, who owns nothing there: the operating system refuses
        # every change even without the checker's audit hook.
        runs.append(WRITES)
    for code in runs:
        out, status = sandbox.run(["-c", code, root], b"", 30, drop=True)
        assert status == 0 and json.loads(out) == [], (out, status)
    assert fixture.intact(root, owner=os.geteuid())


def test_the_sandbox_refuses_extended_attribute_changes_and_the_after_check_covers_the_rest(tmp_path):
    for event in ("os.setxattr", "os.removexattr"):
        with pytest.raises(PermissionError):
            child.audit(event, (str(tmp_path), "user.x", b"1", 0))
    # What Python raises no audit event for (os.mkfifo, os.mknod), or audits without refusing (fcntl.ioctl),
    # still changes the folder's entries or change times, which the check after the check sees.
    root = fixture.build_at(str(tmp_path / "copy" / fixture.NAME), public=False, writable=True)
    offered = (root, fixture.signature(root))
    os.mkfifo(os.path.join(root, "empty", "fifo"))
    assert not fixture.intact(root) and engine.fixture_changed(offered)


@needs_fixture
def test_writes_into_the_fixture_are_set_aside_and_leave_it_unchanged():
    old = """
        import os

        def stamp(path: str) -> int:
            with open(os.path.join(path, "stamp.txt"), "w") as handle:
                return handle.write("x")
        """
    new = swap(old, '"x"', '"y"')
    result = check(old, new, "stamp")
    assert result["status"] == "unknown" and result["counts"]["strong"] == 0, result
    assert result["excluded"].get("sandbox", 0) > 0
    assert fixture.intact(fixture.ensure(), owner=os.geteuid())


def test_a_fixture_folder_changed_during_a_check_is_noticed(tmp_path):
    root = fixture.build_at(str(tmp_path / "copy" / fixture.NAME), public=False)
    offered = (root, fixture.signature(root))
    for path in fixture.offered(root):          # reading changes nothing the check compares
        if os.path.isdir(path):
            os.listdir(path)
        else:
            with open(path, "rb") as handle:
                handle.read()
    assert not engine.fixture_changed(offered)
    time.sleep(0.05)
    notes = os.path.join(root, "notes.txt")
    info = os.stat(notes)
    os.utime(notes, ns=(info.st_atime_ns, info.st_mtime_ns))      # the same times: only its change time moves
    assert fixture.intact(root) and engine.fixture_changed(offered)
    offered = (root, fixture.signature(root))
    fixture._remove(root)                                        # replaced by an identical copy
    fixture.build_at(root, public=False)
    assert fixture.intact(root) and engine.fixture_changed(offered)
    offered = (root, fixture.signature(root))
    os.chmod(root, 0o755)                                        # a file added
    open(os.path.join(root, "added.txt"), "w").close()
    os.chmod(root, fixture.DIR_MODE)
    assert engine.fixture_changed(offered)


@pytest.fixture
def own_place(monkeypatch):
    """A place for the fixture folder that only this test uses: at the usual one, a check that is in flight in any other
    process (another run of these tests, say) rightly keeps ensure() from putting access times back."""
    above = os.path.dirname(os.path.dirname(fixture.location()))   # not tmp_path: it may be under the sandbox's private /tmp
    os.makedirs(above, exist_ok=True)
    place = tempfile.mkdtemp(prefix="claimcheck-test-", dir=above)
    os.chmod(place, 0o755)
    root = os.path.join(place, fixture.NAME)
    monkeypatch.setattr(fixture, "location", lambda uid=None: root)
    yield root
    if fixture.HELD[0] is not None and fixture.HELD[0][0] == root:
        os.close(fixture.HELD[0][1])
        fixture.HELD[0] = None
    fixture._remove(place)


@needs_fixture
def test_ensure_puts_back_access_times_that_reading_moved(tmp_path, own_place):
    copy = fixture.build_at(str(tmp_path / "copy" / fixture.NAME), public=False)
    notes = os.path.join(copy, "notes.txt")
    os.utime(notes, (time.time(), os.stat(notes).st_mtime))      # what a read does on a strictatime mount
    assert fixture.times_moved(copy) and fixture.intact(copy)
    fixture.reset_times(copy)
    assert not fixture.times_moved(copy) and fixture.intact(copy)
    assert os.stat(notes).st_atime_ns == fixture.ATIME * 10 ** 9
    root = fixture.ensure()
    assert root == own_place, fixture.WHY
    notes = os.path.join(root, "notes.txt")
    os.utime(notes, (time.time(), os.stat(notes).st_mtime))
    assert fixture.ensure() == root and os.stat(notes).st_atime_ns == fixture.ATIME * 10 ** 9
    assert fixture.intact(root, owner=os.geteuid())


@needs_fixture
def test_a_check_in_flight_is_not_ended_by_another_check_putting_times_back(own_place):
    # Putting access times back changes the change time, which a check compares when it ends.  While this process
    # holds the folder (a check in flight), another process's ensure() leaves the times as they are; once no check
    # holds it, an ensure() puts them back.
    root = fixture.ensure()
    notes = os.path.join(root, "notes.txt")
    os.utime(notes, (time.time(), os.stat(notes).st_mtime))      # what a read does on a strictatime mount
    offered = (root, fixture.signature(root))
    other = [sys.executable, "-B", "-c", f"import sys; sys.path.insert(0, {os.getcwd()!r}); from tq.claimcheck import fixture; "
             f"fixture.location = lambda uid=None: {own_place!r}; print(fixture.ensure())"]
    try:
        run = subprocess.run(other, capture_output=True, text=True, timeout=60)
        assert run.stdout.strip() == root, run.stdout + run.stderr
        assert fixture.times_moved(root) and not engine.fixture_changed(offered)
    finally:
        fixture.release()
    run = subprocess.run(other, capture_output=True, text=True, timeout=60)
    assert run.stdout.strip() == root and not fixture.times_moved(root), run.stdout + run.stderr
    assert fixture.intact(root, owner=os.geteuid())


@needs_fixture
def test_copies_for_ordinary_users_and_scripts_can_be_removed_by_their_owner(tmp_path):
    def mode_set(base):
        found = set()
        for dirpath, dirnames, filenames in os.walk(base):
            found.add(("dir", stat.S_IMODE(os.lstat(dirpath).st_mode)))
            found |= {("file", stat.S_IMODE(os.lstat(os.path.join(dirpath, n)).st_mode)) for n in filenames}
        return found
    user = fixture.build_at(str(tmp_path / "user" / fixture.NAME), public=False, writable=True)
    assert mode_set(user) == {("dir", 0o755), ("file", 0o644)} and fixture.intact(user)
    assert not fixture.intact(user, writable=False) and fixture.intact(user, writable=True)
    held = fixture.build_at(str(tmp_path / "held" / fixture.NAME), public=False, writable=False)
    assert mode_set(held) == {("dir", 0o555), ("file", 0o444)} and fixture.intact(held)
    # Where the checker keeps it: read-only as root (the sandbox's user is another user), owner-writable otherwise.
    root = fixture.ensure()
    assert fixture.intact(root, writable=os.geteuid() != 0)
    # `rm -rf`, as the user who made it, takes a writable copy away.
    subprocess.run(["rm", "-rf", user], check=True)
    assert not os.path.exists(user)
    # A copy a repro script makes in the temporary folder is writable, and discard removes it with its folder.
    import tempfile
    os.mkdir(tmp_path / "temporary")
    original = tempfile.tempdir
    tempfile.tempdir = str(tmp_path / "temporary")
    try:
        made, note = fixture.for_script("/proc/claimcheck-test/" + fixture.NAME)
        assert made and mode_set(made) == {("dir", 0o755), ("file", 0o644)}
        fixture.discard(str(tmp_path / "temporary" / "elsewhere" / fixture.NAME))   # not one it made: left alone
        fixture.discard(made)
        assert os.listdir(tmp_path / "temporary") == []
        # A copy of the folder root keeps has its modes (read-only): code that asks whether it may write there sees
        # in the script's copy what it saw in the check.
        made, note = fixture.for_script(fixture.location(uid=0) + "-missing")
        assert made and mode_set(made) == {("dir", 0o755), ("file", 0o644)}   # (not root's place: writable)
        fixture.discard(made)
        real = fixture.location
        try:
            fixture.location = lambda uid=None: "/proc/claimcheck-test/" + fixture.NAME if uid == 0 else str(tmp_path / "mine")
            made, note = fixture.for_script("/proc/claimcheck-test/" + fixture.NAME)
            assert made and mode_set(made) == {("dir", 0o555), ("file", 0o444)}, note
            fixture.discard(made)
        finally:
            fixture.location = real
        assert os.listdir(tmp_path / "temporary") == []
        # A temporary folder whose path holds a character a copy's path may not (a space): the copy goes in /tmp or
        # /var/tmp instead, and discard still removes it.
        os.mkdir(tmp_path / "tmp space")
        tempfile.tempdir = str(tmp_path / "tmp space")
        made, note = fixture.for_script("/proc/claimcheck-test/" + fixture.NAME)
        assert made and os.path.dirname(os.path.dirname(made)) in ("/tmp", "/var/tmp") and "made it at" in note, note
        fixture.discard(made)
        assert not os.path.exists(os.path.dirname(made))
    finally:
        tempfile.tempdir = original


@needs_fixture
def test_a_second_copy_goes_where_its_path_shares_no_folder_name_with_the_fixtures(tmp_path, monkeypatch):
    # The place a repro script run elsewhere puts its copy (the temporary folder) shares no folder name with the
    # checker's: neither does the second copy the checker tries the script on.
    monkeypatch.setattr(fixture, "under_private_temp", lambda path: False)
    monkeypatch.setattr(fixture, "reachable_by_all", lambda path: True)
    near, apart = tmp_path / "cache", tmp_path / "srv"
    for folder in (near, apart):
        folder.mkdir()
        os.chmod(folder, 0o755)
    root = "/nowhere/cache/claimcheck/" + fixture.NAME
    if os.geteuid() == 0:
        monkeypatch.setattr(fixture, "ELSEWHERE_BASES", (str(near), str(apart)))
    else:
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(near))
        monkeypatch.setenv("HOME", str(apart))
    assert fixture.elsewhere_base(root) == str(apart)
    os.chmod(apart, 0o775)   # others could swap the copy: not used
    assert fixture.elsewhere_base(root) == str(near)
    # Failing every other place, the folder that holds the fixture: the copy's path differs in length all the same.
    os.chmod(near, 0o775)
    holding = tmp_path / "holding"
    holding.mkdir()
    os.chmod(holding, 0o755)
    assert fixture.elsewhere_base(root) is None   # (no folder holds the fixture at /nowhere)
    assert fixture.elsewhere_base(str(holding / fixture.NAME)) == str(holding)
    monkeypatch.undo()
    # Where the checker makes it here: with the fixture's modes, owned by the user who runs the code (the sandbox's
    # user as root), as a script's copy is owned by whoever runs it, and removed with its folder.
    root = fixture.ensure()
    copy = fixture.elsewhere(root)
    assert copy is not None or os.geteuid() != 0   # (as root the folder that holds the fixture will always do)
    if copy is not None:
        try:
            above = lambda path: {part for part in os.path.dirname(path).split(os.sep) if part}
            if os.geteuid() == 0 and os.path.dirname(os.path.dirname(copy)) != os.path.dirname(root):
                assert not above(root) & above(os.path.dirname(copy)), (root, copy)
            runner = fixture.SANDBOX_UID if os.geteuid() == 0 else os.geteuid()
            assert fixture.intact(copy, owner=runner, writable=os.geteuid() != 0), copy
            assert os.path.basename(os.path.dirname(copy)).startswith("claimcheck-fixture-")
        finally:
            fixture.remove_copy(copy)
        assert not os.path.exists(os.path.dirname(copy))


def test_the_fixture_folder_is_named_by_what_it_holds(monkeypatch):
    import re
    assert re.fullmatch(r"fixture-[0-9a-f]{12}", fixture.NAME) and fixture._name() == fixture.NAME
    changed = tuple((rel, (content + "x") if rel == "notes.txt" else content, mtime) for rel, content, mtime in fixture.TREE)
    monkeypatch.setattr(fixture, "TREE", changed)
    assert fixture._name() != fixture.NAME          # another checker version's tree: another folder
    monkeypatch.undo()
    monkeypatch.setattr(fixture, "ATIME", fixture.ATIME + 1)
    assert fixture._name() != fixture.NAME


def test_a_check_without_the_fixture_says_why(monkeypatch):
    monkeypatch.setattr(engine.fixture, "location", lambda uid=None: None)
    result = check(READ_OLD, READ_NEW, "first_line")
    assert result["status"] == "unknown" and "raised on every input" in result["reason"], result
    assert any(note.startswith("no sample folder was offered to the path inputs") and "temporary folder" in note
               for note in result.get("notes", [])), result.get("notes")
    # A function with no path input gets no such note.
    plain = """
        def double(n: int) -> int:
            return n * 2
        """
    assert "notes" not in check(plain, swap(plain, "n * 2", "n + n"), "double")


def test_reports_say_once_what_paths_in_the_sample_folder_name():
    from tq.claimcheck import cli
    root = "/var/cache/claimcheck/" + fixture.NAME
    row = lambda name, call: {"status": "counterexample", "tier": "A", "path": "m.py", "qualname": name, "fixture": root,
                              "counterexample": {"call": call, "class": "value", "old": {"kind": "return", "value": "1"},
                                                 "new": {"kind": "return", "value": "2"}}}
    results = [row("f", f"f({root + '/notes.txt'!r})"), row("g", f"g({root!r})")]
    comment = cli.markdown_report(results, "no behavior change")
    assert comment.count("name the checker's own sample folder") == 1 and root in comment
    import io
    text = io.StringIO()
    cli.report(results, "no behavior change", out=text)
    assert text.getvalue().count("name the checker's own sample folder") == 1
    # Calls that do not name it: no such sentence.
    assert "sample folder" not in cli.markdown_report([row("f", "f('/elsewhere')")], "no behavior change")


READ_OLD = """
    def first_line(file_path: str) -> str:
        with open(file_path) as handle:
            return handle.readline().strip()
    """
READ_NEW = """
    def first_line(file_path: str) -> str:
        with open(file_path) as handle:
            line = handle.readline()
        return line.strip()
    """


def test_fixture_folder_lets_the_check_reach_listing_code_equivalent_pair():
    new = """
        import os

        def count_text_files(directory: str) -> int:
            total = 0
            for name in os.listdir(directory):
                if name.endswith(".txt"):
                    total += 1
            return total
        """
    no_difference(check(FOLDER_OLD, new, "count_text_files"))


@needs_fixture
def test_fixture_folder_lets_the_check_read_files_equivalent_pair(monkeypatch):
    no_difference(check(READ_OLD, READ_NEW, "first_line"))
    # Without the folder no generated path names a file, and the old version raises on every input.
    monkeypatch.setattr(engine.fixture, "ensure", lambda: None)
    result = check(READ_OLD, READ_NEW, "first_line")
    assert result["status"] == "unknown" and "raised on every input" in result["reason"], result


@needs_fixture
def test_fixture_folder_lets_the_check_read_files_differing_pair(tmp_path):
    new = swap(READ_OLD, "readline().strip()", "readline().strip().upper()")
    found, _ = counterexample(check(READ_OLD, new, "first_line"), tmp_path)
    assert fixture.ensure() in found["call"]


@needs_fixture
def test_fixture_folder_lets_the_check_reach_listing_code_differing_pair(tmp_path):
    new = swap(FOLDER_OLD, 'n.endswith(".txt")', 'n.endswith(".txt") and not n.startswith("e")')
    result = check(FOLDER_OLD, new, "count_text_files")
    found, out = counterexample(result, tmp_path)
    root = fixture.ensure()
    assert root in found["call"]
    script = result["repro"]["script"]
    assert "def make_fixture" in script and json.dumps(root) in script
    # Where the script cannot make the folder where the check had it, it makes it in a new temporary folder and
    # points the input there.
    elsewhere = "/proc/claimcheck-test/" + fixture.NAME
    moved = dict(result, repro=dict(result["repro"], script=script.replace(root, elsewhere)))
    temporary = tmp_path / "temporary"
    temporary.mkdir()
    code, out = run_repro(moved, tmp_path, env={"TMPDIR": str(temporary)}, name="moved.py")
    assert code == 1 and "the versions differ" in out and "made it at" in out, out
    # The call it prints names the paths it called with, and it removes its copy when it ends.
    shown = next(line for line in out.splitlines() if line.startswith("call:"))
    assert str(temporary) in shown and elsewhere not in shown and root not in shown, shown
    assert not any(p.name.startswith("claimcheck-fixture-") for p in temporary.iterdir())
    # A script whose input does not name the folder is the same as without this feature.
    assert "make_fixture" not in check(PATH_OLD, swap(PATH_OLD, '"missing "', '"gone "'), "describe")["repro"]["script"]


def test_copies_of_sample_folder_paths_are_only_ever_exact():
    root = "/var/cache/claimcheck/" + fixture.NAME
    path = root + "/notes.txt"
    seen = {tuple(v) for v in draws(strategies.correlated([path, "other"], root), 60)}
    assert seen == {(path, "other"), (path, path)}         # never upper-cased, padded or cut: a script moves it as text
    seen = {tuple(v) for v in draws(strategies.correlated(["abc", "other"], root), 200)}
    assert {("abc", "ABC"), ("abc", "abc ")} <= seen       # other strings still get the derived copies


@needs_fixture
def test_a_difference_that_hangs_on_the_sample_folders_place_carries_a_caveat(tmp_path):
    root = fixture.ensure()
    width = len(os.path.join(root, "notes.txt"))
    old = f"""
        import os

        def short_name(path: str) -> str:
            if not os.path.exists(path):
                raise FileNotFoundError(path)
            return path if len(path) <= {width} else "..." + path[-30:]
        """
    result = check(old, swap(old, f"<= {width}", f"< {width}"), "short_name")
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result.get("reason")
    assert root in result["counterexample"]["call"] and result["counterexample"]["fixture_elsewhere"] is False
    assert result["tier"] == "B" and any("depends on where the checker's sample folder is or its permissions" in c
                                         for c in result["caveats"])
    # One that hangs on who owns the folder: the second copy is owned by the user who runs the code, as a script's
    # own copy is owned by whoever runs it, so the difference does not come back there.
    if os.geteuid() == 0:
        owner_old = """
            import os

            def mine(path: str) -> bool:
                return os.path.exists(path) and os.stat(path).st_uid == os.geteuid()
            """
        owner_new = swap(owner_old, "os.stat(path).st_uid == os.geteuid()", "os.access(path, os.R_OK)")
        result = check(owner_old, owner_new, "mine")
        assert result["status"] == "counterexample" and result["counterexample"]["fixture_elsewhere"] is False, result
        assert result["tier"] == "B" and any("its permissions" in c for c in result["caveats"]), result["caveats"]
    # A difference that does not hang on the folder's place comes back with the folder elsewhere: tier A.
    new = swap(READ_OLD, "readline().strip()", "readline().strip().upper()")
    result = check(READ_OLD, new, "first_line")
    assert result["counterexample"]["fixture_elsewhere"] is True and result["tier"] == "A", result.get("caveats")


def test_the_old_version_raising_on_every_input_still_means_unknown():
    old = """
        def size_of(path: str) -> int:
            raise NotImplementedError(path)
        """
    new = swap(old, "NotImplementedError(path)", "NotImplementedError('size_of: ' + path)")
    result = check(old, new, "size_of")
    assert result["status"] == "unknown" and "raised on every input" in result["reason"], result


CHDIR_OLD = """
    import os

    def enter(directory: str) -> str:
        previous = os.getcwd()
        try:
            os.chdir(directory)
        except OSError:
            return "missing"
        return previous
    """


def test_a_call_that_changes_the_working_folder_leaves_later_calls_alone(tmp_path):
    # The fixture's folders are places to change into; every call, in every copy, starts where the first one did.
    new = swap(CHDIR_OLD, "previous = os.getcwd()", "previous = os.path.abspath(os.curdir)")
    result = check(CHDIR_OLD, new, "enter")
    no_difference(result)
    assert result["counts"]["excluded"] == 0
    here = os.getcwd()
    _, _, tier, _ = judged(job_for(CHDIR_OLD, new, "enter"), {"args": [os.path.dirname(here)], "kwargs": {}, "self": None}, "w")
    assert tier == "same" and os.getcwd() == here
    found, out = counterexample(check(CHDIR_OLD, swap(CHDIR_OLD, "return previous", "return previous + '/'"), "enter"), tmp_path)
    assert os.getcwd() == here


CHDIR_LOAD_OLD = """
    import os

    os.chdir(os.path.dirname(os.__file__))   # a script that works from its own folder

    def count(suffix: str) -> int:
        return len([name for name in os.listdir(".") if name.endswith(suffix)])
    """


def test_the_folder_a_module_moves_to_as_it_loads_is_where_its_calls_run():
    # As in a process of its own: each copy keeps its own working folder, so the folder its module moved to as it
    # loaded is where its calls run, and naming that folder outright instead changes nothing.
    new = swap(CHDIR_LOAD_OLD, 'os.listdir(".")', "os.listdir(os.path.dirname(os.__file__))")
    result = check(CHDIR_LOAD_OLD, new, "count")
    no_difference(result)
    assert result["counts"]["excluded"] == 0


SHELL_OLD = """
    import os

    class Shell:
        def __init__(self):
            self._where = os.getcwd()

        def cd(self, directory: str) -> str:
            left = os.getcwd()
            os.chdir(directory)
            self._where = os.getcwd()
            return left
    """


def test_the_folder_a_call_moves_to_is_where_the_copys_next_call_starts():
    # A second call on the same instance starts where the first left the copy, so asking the process where it is and
    # remembering where it went agree, as they do in real use (the fixture's folders are places to move to).
    result = check(SHELL_OLD, swap(SHELL_OLD, "left = os.getcwd()", "left = self._where"), "Shell.cd")
    no_difference(result)
    assert result["counts"].get("repeat_examples", 0) > 0


MOVED_OLD = """
    import os

    def where(name: str) -> str:
        return os.path.join(os.getcwd(), name)
    """


def test_one_copys_move_never_moves_another_copy_or_the_checker():
    from tq.claimcheck import runtime
    here = os.getcwd()
    library = os.path.dirname(os.__file__)
    new = swap(MOVED_OLD, "import os\n", "import os\n\n    os.chdir(os.path.dirname(os.__file__))\n")
    job = job_for(MOVED_OLD, new, "where")
    worlds = (runtime.World(job["old"], "mo"), runtime.World(job["new"], "mn"), runtime.World(job["old"], "mc"))
    targets = {"old": job["target_old"], "new": job["target_new"]}
    for _ in range(2):   # the new copy stays where its module took it; the old copies stay where they started
        old, new_outcome, tier, _ = child.judge(*worlds, targets, {"args": ["x"], "kwargs": {}, "self": None}, 1.0)
        assert tier == "strong" and os.getcwd() == here
        assert old.summary()["value"] == repr(os.path.join(here, "x")), old.summary()
        assert new_outcome.summary()["value"] == repr(os.path.join(library, "x")), new_outcome.summary()


def test_the_folders_of_copies_that_are_gone_are_let_go_of_without_running_code_in_the_collector():
    # A copy holds its folder open until it is gone.  The garbage collector can find it gone deep in a recursion,
    # with no room left for a Python frame: what it calls then runs no Python code, and the next copy lets go.
    import gc
    from tq.claimcheck import runtime
    empty = {"modules": {}}   # (a copy with no code: only its folder matters here)
    held = lambda: sum(count for _, count in runtime._HELD.values())
    gc.collect()
    runtime._let_go_of_gone()   # (copies earlier tests left)
    unraisable, hook, collecting = [], sys.unraisablehook, gc.isenabled()
    others = gc.callbacks[:]   # (other libraries' own, such as Hypothesis's timing of the collector, are not ours)
    gc.disable()   # the collector runs only where this test runs it
    try:
        before = held()
        worlds = [runtime.World(empty, f"g{i}") for i in range(4)]
        assert held() == before + 4
        for world in worlds:
            world.me = world   # a cycle: only the collector frees it
        del worlds, world
        sys.unraisablehook = unraisable.append
        gc.callbacks.clear()

        def deep():
            try:
                deep()
            except RecursionError:   # the deepest frame there is room for: the collector runs here
                gc.collect()
        deep()
    finally:
        sys.unraisablehook = hook
        gc.callbacks[:] = others
        if collecting:
            gc.enable()
    assert unraisable == [] and len(runtime._GONE) >= 4
    runtime.World(empty, "g-next")
    assert held() <= before + 1 and not runtime._GONE


JOIN_OLD = """
    import os

    def absolute(name: str) -> str:
        if name.startswith("/"):
            return name
        return os.getcwd() + "/" + name
    """


def test_a_difference_only_the_starting_folder_shows_reproduces_from_any_folder(tmp_path):
    # The check runs the code from /, where os.getcwd() + "/" doubles the slash; the repro script starts every copy
    # there too, so the difference shows wherever a developer runs it.
    result = check(JOIN_OLD, swap(JOIN_OLD, 'os.getcwd() + "/" + name', "os.path.join(os.getcwd(), name)"), "absolute")
    assert result["status"] == "counterexample" and result["tier"] == "A", result.get("reason")
    assert "'//" in result["counterexample"]["old"]["value"], result["counterexample"]
    code, out = run_repro(result, tmp_path, cwd=str(tmp_path))
    assert code == 1 and "the versions differ" in out, out


# -- 4. keyword-only dataclass fields ----------------------------------------------------------

KW_OLD = """
    from dataclasses import dataclass

    @dataclass(kw_only=True)
    class Options:
        width: int
        label: str = "x"

    def render(opts: Options) -> str:
        if opts.width < 0:
            return ""
        return opts.label * min(opts.width, 3)
    """


def test_keyword_only_fields_are_passed_by_keyword():
    specs = spec_of("""
        from dataclasses import dataclass, field, KW_ONLY
        import dataclasses

        @dataclass(kw_only=True)
        class A:
            x: int
            y: int = 0

        @dataclass
        class B:
            x: int
            _: KW_ONLY
            y: int
            z: int = field(default=0, kw_only=False)

        @dataclass
        class C:
            x: int = field(kw_only=True)
            y: int = 0

        @dataclass
        class D:
            x: int
            _: dataclasses.KW_ONLY
            y: int = 1

        def f(a: A, b: B, c: C, d: D): ...
        """, "f")
    kinds = {name: [(p["name"], p["kind"], p["default"]) for p in spec["params"]] for name, spec in specs.items()}
    assert kinds["a"] == [("x", "kw", False), ("y", "kw", True)]
    assert kinds["b"] == [("x", "pos_or_kw", False), ("y", "kw", False), ("z", "pos_or_kw", True)]
    assert kinds["c"] == [("x", "kw", False), ("y", "pos_or_kw", True)]
    assert kinds["d"] == [("x", "pos_or_kw", False), ("y", "kw", True)]


def test_keyword_only_dataclass_inputs_equivalent_pair():
    new = swap(KW_OLD, '        if opts.width < 0:\n            return ""\n        return opts.label * min(opts.width, 3)',
               "        return opts.label * max(0, min(opts.width, 3))")
    no_difference(check(KW_OLD, new, "render"))


def test_keyword_only_dataclass_inputs_differing_pair(tmp_path):
    new = swap(KW_OLD, "min(opts.width, 3)", "min(opts.width, 4)")
    found, _ = counterexample(check(KW_OLD, new, "render"), tmp_path)
    assert "Options(width=" in found["call"]


# -- 5. abc.ABC and typing.Generic bases -------------------------------------------------------

ABC_OLD = """
    from abc import ABC
    from typing import Generic, TypeVar

    T = TypeVar("T")

    class Scaler(ABC):
        def scale(self, x: int) -> int:
            if x > 100:
                return 100
            return x * 2

    class Box(Generic[T]):
        def wrap(self, item: str) -> str:
            return "[" + item + "]"
    """


def test_abstract_and_generic_bases_build_like_object():
    specs = spec_of(ABC_OLD + """
    import abc, typing
    class Plain(abc.ABC):
        pass

    class Typed(typing.Generic[T]):
        pass

    def f(a: Scaler, b: Box, c: Plain, d: Typed): ...
    """, "f")
    assert all(spec["t"] == "class" and spec["params"] == [] for spec in specs.values()), specs


def test_abstract_base_method_equivalent_pair():
    new = swap(ABC_OLD, "            if x > 100:\n                return 100\n            return x * 2",
               "            return 100 if x > 100 else 2 * x")
    no_difference(check(ABC_OLD, new, "Scaler.scale"))
    new = swap(ABC_OLD, 'return "[" + item + "]"', 'return f"[{item}]"')
    no_difference(check(ABC_OLD, new, "Box.wrap"))


def test_abstract_base_method_differing_pair(tmp_path):
    new = swap(ABC_OLD, "return x * 2", "return x + x + 1")
    found, _ = counterexample(check(ABC_OLD, new, "Scaler.scale"), tmp_path)
    assert found["call"].startswith("Scaler().scale(")
    new = swap(ABC_OLD, 'return "[" + item + "]"', 'return "(" + item + ")"')
    counterexample(check(ABC_OLD, new, "Box.wrap"), tmp_path)


def test_a_class_with_abstract_methods_is_still_set_aside():
    old = """
        from abc import ABC, abstractmethod

        class Shape(ABC):
            @abstractmethod
            def area(self) -> float: ...

            def double(self, x: int) -> int:
                return x * 2
        """
    new = swap(old, "return x * 2", "return x * 3")
    result = check(old, new, "Shape.double")
    assert result["status"] == "unknown" and result["counts"]["strong"] == 0, result


# -- 6. classes named only in postponed annotations --------------------------------------------

FUTURE_OLD = """
    from __future__ import annotations

    class Event:
        def __init__(self, name: str, size: int):
            self.name = name
            self.size = size

    class Pipeline:
        def handle(self, event: Event) -> str:
            if event.size > 10:
                return "big " + event.name
            return "small " + event.name
    """
STRING_OLD = """
    class Event:
        def __init__(self, name: str, size: int):
            self.name = name
            self.size = size

    def handle(event: "Event") -> str:
        if event.size > 10:
            return "big " + event.name
        return "small " + event.name
    """


def test_classes_named_only_in_annotations_are_kept_in_the_slice(monkeypatch):
    from tq.claimcheck import functions
    for source, name in ((FUTURE_OLD, "Pipeline.handle"), (STRING_OLD, "handle")):
        old = textwrap.dedent(source)
        new = swap(old, '"big "', '"large "')
        change = next(c for c in functions.changes(old, new) if c["qualname"] == name)
        job, reason = engine.build_job(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change)
        assert reason is None and ("m", "Event") in engine.input_classes(job["params"], job["self"])
        for version in ("old", "new"):
            assert "class Event" in job[version]["modules"]["m"]["source"]
        # The slice alone leaves the class out: nothing it runs reads the name.
        monkeypatch.setattr(engine, "keep_classes", lambda slicer, classes, entry=None: ({}, [], False))
        job, reason = engine.build_job(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change)
        assert "class Event" not in job["old"]["modules"]["m"]["source"]
        monkeypatch.undo()


def test_postponed_annotation_classes_equivalent_pair():
    new = swap(FUTURE_OLD, '            if event.size > 10:\n                return "big " + event.name\n'
                           '            return "small " + event.name',
               '            size = "big" if event.size > 10 else "small"\n            return size + " " + event.name')
    no_difference(check(FUTURE_OLD, new, "Pipeline.handle"))
    new = swap(STRING_OLD, 'return "small " + event.name', 'return f"small {event.name}"')
    no_difference(check(STRING_OLD, new, "handle"))


def test_postponed_annotation_classes_differing_pair(tmp_path):
    new = swap(FUTURE_OLD, "event.size > 10", "event.size >= 10")
    found, _ = counterexample(check(FUTURE_OLD, new, "Pipeline.handle"), tmp_path)
    assert "Event(" in found["call"]
    new = swap(STRING_OLD, '"small " + event.name', '"small: " + event.name')
    counterexample(check(STRING_OLD, new, "handle"), tmp_path)


def test_a_version_without_the_input_class_runs_as_before():
    # The new version has no Event at all: it is not refused; its inputs of that class are set aside there, as they
    # were before classes were kept in the slice, and the result says why.
    new = swap(swap(STRING_OLD, "class Event:", "class Happening:"), '"small " + event.name', '"small: " + event.name')
    result = check(STRING_OLD, new, "handle")
    assert result["status"] == "unknown" and result["counts"]["examples"] > 0, result
    assert result["excluded"] == {"return/invalid": result["counts"]["examples"]}
    assert result["notes"] == ["the inputs need the class Event (module m), which the new version does not define "
                               "there: inputs built from it are set aside"]


POINT = "from dataclasses import dataclass\n\n@dataclass\nclass Point:\n    x: int\n    y: int\n"
NORM_OLD = """
    from models import Point

    def norm1(p: Point, scale: int) -> int:
        if scale < 0:
            raise ValueError("negative scale")
        return (abs(p.x) + abs(p.y)) * scale
    """


def check_trees(old_files, new_files, name, path="m.py"):
    results = engine.check_file(DictTree({k: textwrap.dedent(v) for k, v in old_files.items()}),
                                DictTree({k: textwrap.dedent(v) for k, v in new_files.items()}), path, budget=BUDGET)
    return {r.get("qualname"): r for r in results}[name]


def test_a_class_moved_behind_a_star_import_is_built_as_before(tmp_path):
    # The new models.py brings Point from geometry.py with `from geometry import *`; m.py still imports it from models.
    old = {"m.py": NORM_OLD, "models.py": POINT}
    new = {"m.py": swap(NORM_OLD, "return (abs(p.x) + abs(p.y)) * scale", "total = abs(p.x) + abs(p.y)\n        return total * scale"),
           "models.py": "from geometry import *\n", "geometry.py": POINT}
    result = check_trees(old, new, "norm1")
    no_difference(result)
    assert result["counts"]["excluded"] == 0
    new["m.py"] = swap(NORM_OLD, "abs(p.y)", "p.y")
    result = check_trees(old, new, "norm1")
    found, _ = counterexample(result, tmp_path)
    assert result["tier"] == "A" and found["call"].startswith("norm1(Point(")


def test_a_class_moved_to_the_module_the_new_version_imports_it_from(tmp_path):
    # models.py no longer has Point; the new m.py imports it from geometry.py, where the new version builds it.
    from tq.claimcheck import functions
    module = """
        from __future__ import annotations
        from typing import Optional
        from models import Point

        def norm1(p: Optional[Point], scale: int) -> int:
            if p is None:
                return scale * 2
            return (abs(p.x) + abs(p.y)) * scale
        """
    old = {"m.py": module, "models.py": POINT + "\nOTHER = 1\n"}
    moved = swap(module, "from models import Point", "from geometry import Point")
    new = {"m.py": swap(moved, "scale * 2", "scale + scale"), "models.py": "OTHER = 1\n", "geometry.py": POINT}
    change = next(c for c in functions.changes(textwrap.dedent(old["m.py"]), textwrap.dedent(new["m.py"])) if c["qualname"] == "norm1")
    job, _ = engine.build_job(DictTree({k: textwrap.dedent(v) for k, v in old.items()}),
                              DictTree({k: textwrap.dedent(v) for k, v in new.items()}), "m.py", change)
    assert job["new"]["classes"] == {"models:Point": ["m", "Point"]} and "classes" not in job["old"]
    result = check_trees(old, new, "norm1")
    no_difference(result)
    assert result["counts"]["excluded"] == 0   # the inputs built from Point are compared too
    new["m.py"] = swap(moved, "abs(p.y)", "p.y")
    result = check_trees(old, new, "norm1")
    found, _ = counterexample(result, tmp_path)
    assert result["tier"] == "A" and "Point(" in found["call"]


# -- 7. strings a pattern matches ------------------------------------------------------------

REGEX_OLD = """
    import re

    TICKET = re.compile(r"^([A-Z]{3})-(\\d{4})$")

    def ticket_number(text: str) -> int:
        match = TICKET.match(text.strip())
        if not match:
            raise ValueError("not a ticket: " + text)
        return int(match.group(2))
    """


def test_patterns_the_body_matches_are_recorded():
    specs = spec_of(r"""
        import re
        WORD = r"^\w+$"
        CODE = re.compile(r"[a-z]{2}\d", re.IGNORECASE)
        NOT_A_PATTERN = 3

        def f(a: str, b, c: str, d: str, e: str, g: str, h: str):
            local = "^x+$"
            re.match(WORD, a)
            CODE.match(b.lower())
            re.fullmatch(local, c, flags=re.M)
            re.search(r"(?<=a)b", d)
            re.compile(r"\d+").fullmatch(e.strip())
            re.match(g, "fixed")
            re.match(NOT_A_PATTERN, h)
        """, "f")
    assert specs["a"]["regex"] == [[r"^\w+$", 0]]
    assert specs["b"] == {"t": "str", "regex": [[r"[a-z]{2}\d", 2]]}
    assert specs["c"]["regex"] == [["^x+$", 8]]
    assert specs["d"]["regex"] == [[r"(?<=a)b", 0]]          # recorded; the strategy skips it (no string matches it in full)
    assert specs["e"]["regex"] == [[r"\d+", 0]]
    assert "regex" not in specs["g"] and "regex" not in specs["h"]    # the pattern, not the string; not a str literal


def test_patterns_hypothesis_cannot_use_are_skipped():
    import re
    assert strategies.pattern_strings(r"(?<=a)b", 0) is None             # a look-behind at the start: no full match
    assert strategies.pattern_strings("[\ud800-\udfff]", 0) is None      # Hypothesis refuses lone surrogates
    assert strategies.pattern_strings(r"a^b", 0) is None
    assert infer.usable_pattern("[", 0) is None and infer.usable_pattern("a" * 300, 0) is None
    kept = strategies.pattern_strings(r"^[A-Z]{3}-\d{4}$", 0)
    assert kept is not None
    spec = {"t": "str", "regex": [["[\ud800-\udfff]", 0], [r"(?<=a)b", 0], [r"^[A-Z]{3}-\d{4}$", 0]]}
    values = draws(strategies.build(spec, {"ints": [], "floats": [], "strs": []}), 150)
    assert any(re.fullmatch(r"[A-Z]{3}-\d{4}", v) for v in values) and any(not re.fullmatch(r"[A-Z]{3}-\d{4}", v) for v in values)
    # Only rejected patterns: the strategy is the usual one.
    plain = {"ints": [], "floats": [], "strs": []}
    base = strategies.texts(plain)
    assert strategies.extended(base, {"t": "str", "regex": [[r"(?<=a)b", 0]]}, plain) is base


def test_pattern_strings_reach_the_changed_lines_equivalent_pair():
    new = swap(REGEX_OLD, "return int(match.group(2))", "number = match.group(2)\n        return int(number, 10)")
    no_difference(check(REGEX_OLD, new, "ticket_number"))


def test_pattern_strings_reach_the_changed_lines_differing_pair(tmp_path):
    new = swap(REGEX_OLD, "return int(match.group(2))", "return int(match.group(2)[1:])")
    found, _ = counterexample(check(REGEX_OLD, new, "ticket_number"), tmp_path)
    assert "-" in found["call"]


def test_pattern_strings_hold_the_line_end_dollar_accepts(tmp_path):
    # `$` matches before a newline that ends the string too, so re.match(r"...$") and re.fullmatch(r"...") (or a
    # search for r"...\Z") differ on a match followed by "\n"; with re.MULTILINE, `^` and `$` match at every line.
    # Strings the pattern matches in full never held either, and these rewrites were no difference.
    import re
    from hypothesis import strategies as st
    assert strategies.line_ends(st.just("a1"), r"[a-z]+\d", 0) is not None
    with_end = strategies.line_ends(st.just("a1"), r"[a-z]+\d$", 0)
    assert set(draws(with_end, 60)) == {"a1", "a1\n"}
    lines = draws(strategies.line_ends(st.just("12"), r"^\d+$", re.MULTILINE), 120)
    assert "12\n" in lines and any("\n" in v and not v.endswith("\n") and v.endswith("12") for v in lines), lines
    dollar = """
        import re

        def is_code(text: str) -> bool:
            return re.match(r"[a-z]+\\d$", text) is not None
        """
    found, _ = counterexample(check(dollar, swap(dollar, 're.match(r"[a-z]+\\d$", text)',
                                                 're.fullmatch(r"[a-z]+\\d", text)'), "is_code"), tmp_path)
    assert "\\n" in found["call"], found
    search = """
        import re

        def has_tail(text: str) -> bool:
            return re.search(r"[A-Z]{3}$", text) is not None
        """
    found, _ = counterexample(check(search, swap(search, "[A-Z]{3}$", "[A-Z]{3}\\Z"), "has_tail"), tmp_path)
    assert "\\n" in found["call"], found
    lines_of = """
        import re

        def has_number_line(text: str) -> bool:
            return re.search(r"^\\d+$", text, re.MULTILINE) is not None
        """
    found, _ = counterexample(check(lines_of, swap(lines_of, ", re.MULTILINE)", ")"), "has_number_line"), tmp_path)
    assert "\\n" in found["call"], found


def test_a_rejected_pattern_does_not_stop_the_check():
    old = """
        import re

        def odd(text: str) -> bool:
            return re.fullmatch("[\\ud800-\\udfff]+", text) is not None or text == "x"
        """
    new = swap(old, 'text == "x"', 'text in ("x",)')
    result = check(old, new, "odd")
    assert result["status"] == "no_difference", result


def test_slow_patterns_are_skipped_or_cut_short_within_the_checks_time(monkeypatch):
    # Strings long by force (a part repeated more than MAX_REPEAT times, a long shortest match) are not made at all.
    assert strategies.too_long(r"\d{300}", 0) and strategies.too_long(r"(?:ab){3000}c", 0) and strategies.too_long(r"x{101}?", 0)
    assert strategies.too_long(r"(?:a{20}){20}", 0)                     # its shortest match is 400 characters
    assert not strategies.too_long(r"[0-9a-f]{64}", 0) and not strategies.too_long(r"^(a|b)*d{2,4000}$", 0)
    started = time.monotonic()
    assert strategies.pattern_strings(r"\d{1000}", 0) is None and strategies.pattern_strings(r"[a-f]{1200}", 0) is None
    assert time.monotonic() - started < 0.5
    # A try that runs past its time, or once the check's time for tries is spent, gives no strings.
    assert strategies.pattern_strings(r"[a-c]{3}-cut", 0, seconds=1e-4) is None
    monkeypatch.setattr(strategies, "PROBE_SPENT", [strategies.CHECK_PROBE_SECONDS])
    assert strategies.pattern_strings(r"[a-c]{3}-spent", 0) is None
    monkeypatch.undo()
    assert strategies.pattern_strings(r"[a-c]{3}-fine", 0) is not None
    # A parameter matched against several such patterns: the check runs as it did without them.
    old = """
        import re

        def kind(text):
            if re.fullmatch(r"\\d{1000}", text):
                return "code"
            if re.fullmatch(r"[a-f]{1200}", text):
                return "hex"
            if re.fullmatch(r"[A-Z]{1500}", text):
                return "upper"
            return "other"
        """
    started = time.monotonic()
    no_difference(check(old, swap(old, 'return "other"', 'other = "other"\n            return other'), "kind"))
    assert time.monotonic() - started < 40


def test_patterns_with_very_wide_classes_are_skipped_and_every_try_keeps_its_time(tmp_path):
    import re
    assert strategies.too_wide("[\\U00010000-\\U0010ffff]", 0) and strategies.too_wide("[\\x00-\\U0010ffff]", re.I)
    assert strategies.too_wide("[\\u0100-\\uffff][\\u0100-\\uffff]", 0)   # two of 65,280 characters each
    assert not strategies.too_wide("[\\u4e00-\\u9fff]+", 0) and not strategies.too_wide("[\\U0001F600-\\U0001F64F]+", 0)
    assert not strategies.too_wide("[^/]+|\\w+|.", 0)
    # In a fresh process that has no tables of Hypothesis's kept on disk, as in the sandbox (its user has no home
    # folder): the first pattern waits for Hypothesis's own preparation, within its limit; then each try, from
    # reading the pattern to the first string, stays within its own, and all of them within the check's.
    script = tmp_path / "probe.py"
    script.write_text(textwrap.dedent(f"""
        import json, re, sys, time
        sys.path.insert(0, {os.getcwd()!r})
        from tq.claimcheck import strategies
        began = time.monotonic()
        wide = [strategies.pattern_strings(p, f) is None for p, f in (("[\\U00010000-\\U0010ffff]", 0),
                ("[\\x00-\\U0010ffff]" * 11, re.I), ("[\\u0100-\\U0010ffff]+", re.I))]
        warmed = time.monotonic()
        cut = strategies.pattern_strings("[\\u0100-\\uffff]{{2}}", 0, seconds=0.02) is None   # wide enough to take longer
        ordinary = strategies.pattern_strings("[0-9a-f]{{8}}-[0-9a-f]{{4}}", 0) is not None
        print(json.dumps({{"wide": wide, "cut": cut, "ordinary": ordinary, "spent": strategies.PROBE_SPENT[0],
                          "after_warm_up": time.monotonic() - warmed, "total": time.monotonic() - began}}))
        """))
    env = dict(os.environ, HOME="/nonexistent", HYPOTHESIS_STORAGE_DIRECTORY=str(tmp_path / "unwritten"))
    os.chmod(tmp_path, 0o555)
    try:
        run = subprocess.run([sys.executable, "-B", str(script)], capture_output=True, text=True, timeout=120, env=env,
                             cwd=str(tmp_path))
    finally:
        os.chmod(tmp_path, 0o755)
    assert run.returncode == 0, run.stderr
    seen = json.loads(run.stdout.strip().splitlines()[-1])
    assert seen["wide"] == [True, True, True] and seen["cut"] and seen["ordinary"], seen
    assert seen["spent"] <= strategies.CHECK_PROBE_SECONDS + 0.2 and seen["after_warm_up"] < 1.5, seen
    assert seen["total"] < strategies.WARM_SECONDS + strategies.CHECK_PROBE_SECONDS + 1, seen


# -- 8. usage through helpers of the same module -----------------------------------------------

HELPER_OLD = """
    def _area(shape):
        return shape.width * shape.height

    def describe(shape) -> str:
        area = _area(shape)
        if area > 50:
            return "large"
        return "small"
    """


def test_usage_through_helpers_is_merged_one_level():
    specs = spec_of("""
        def _keys(cfg, n):
            return cfg["host"], n.lower()

        def _deeper(x):
            return x.never_seen

        def _middle(x):
            return _deeper(x)

        def _a(x):
            return _b(x) + x.from_a

        def _b(x):
            return _a(x) + x.from_b

        def f(c, n, w, r, thing):
            _keys(c, n=n)
            _middle(w)
            _weak(thing)
            r = r or 1
            return _keys(r, "")

        def g(x):
            return _a(x)

        def h(x):
            return h(x) + x.own

        def _weak(thing):
            return thing[0] + 1
        """, "f")
    assert specs["c"]["keys"] == ["host"] and specs["n"] == {"t": "str"}
    assert specs["w"] == {"t": "any"}                      # _deeper is two levels down
    assert specs["thing"] == {"t": "any"}                  # a helper's indexing and arithmetic are not passed on
    assert "keys" not in str(specs["r"])                   # rebound before the call: not followed
    loop = spec_of("""
        def _a(x):
            return _b(x) + x.from_a
        def _b(x):
            return _a(x) + x.from_b
        def g(x):
            return _a(x)
        def h(x):
            return h(x) + x.own
        """, "g")
    assert loop["x"] == {"t": "obj", "attrs": {"from_a": {"t": "any"}}}   # _a's own usage only, no loop
    assert spec_of("def h(x):\n    return h(x) + x.own\n", "h")["x"] == {"t": "obj", "attrs": {"own": {"t": "any"}}}
    method = spec_of("""
        class Service:
            def run(self, data: dict):
                return self._inner(data)

            def _inner(self, d):
                return d["inner"]
        """, "run", method=True)
    assert method["data"]["keys"] == ["inner"]
    # A name the caller binds itself is not the module's function, and a rebound self is not the instance.
    shadowed = """
        def _keys(cfg):
            return cfg["host"]

        def by_default(c, _keys=_keys):
            return _keys(c)

        def by_import(c):
            from elsewhere import _keys
            return _keys(c)

        def by_assignment(c):
            _keys = len
            return _keys(c)

        class Service:
            def _inner(self, d):
                return d["inner"]

            def rebinds(self, data: dict):
                self = Service()
                return self._inner(data)
        """
    for name in ("by_default", "by_import", "by_assignment"):
        assert "keys" not in str(spec_of(shadowed, name)["c"]), name
    assert "keys" not in spec_of(shadowed, "rebinds", method=True)["data"]


SERVICE_OLD = """
    class Shapes:
        def describe(self, shape):
            return self._size(shape)

        def _size(self, s):
            area = s.width * s.height
            if area > 50:
                return "large"
            return "small"
    """


def test_a_helper_called_through_self_is_followed_in_a_real_check(tmp_path):
    # The engine's function node comes from its own parse of the file, not from the slice's tree: without the
    # helper's usage the old version raised on every input.
    from tq.claimcheck import functions
    new = swap(SERVICE_OLD, "return self._size(shape)", "size = self._size(shape)\n            return size.title()")
    change = next(c for c in functions.changes(textwrap.dedent(SERVICE_OLD), textwrap.dedent(new))
                  if c["qualname"] == "Shapes.describe")
    job, _ = engine.build_job(DictTree({"m.py": textwrap.dedent(SERVICE_OLD)}), DictTree({"m.py": textwrap.dedent(new)}),
                              "m.py", change)
    assert [sorted(p["spec"].get("attrs", {})) for p in job["params"]] == [["height", "width"]]
    found, _ = counterexample(check(SERVICE_OLD, new, "Shapes.describe"), tmp_path)
    assert found["call"].startswith("Shapes().describe(types.SimpleNamespace(")


def test_usage_through_helpers_equivalent_pair():
    new = swap(HELPER_OLD, '        if area > 50:\n            return "large"\n        return "small"',
               '        return "large" if area > 50 else "small"')
    no_difference(check(HELPER_OLD, new, "describe"))


def test_usage_through_helpers_differing_pair(tmp_path):
    new = swap(HELPER_OLD, 'return "small"', 'return "little"')
    found, _ = counterexample(check(HELPER_OLD, new, "describe"), tmp_path)
    assert "SimpleNamespace(" in found["call"]


# -- 9. objects built from usage hold only what the old version reads -------------------------------

AREA_OLD = """
    def describe(shape) -> str:
        if shape.width * shape.height > 50:
            return "large"
        return "small"

    class Rect:
        def __init__(self, width, height):
            self.width = width
            self.height = height

        def area(self):
            return self.width * self.height
    """
AREA_NEW = swap(AREA_OLD, "if shape.width * shape.height > 50:", "if shape.area() > 50:")


def job_for(old, new, name):
    from tq.claimcheck import functions
    old, new = textwrap.dedent(old), textwrap.dedent(new)
    change = next(c for c in functions.changes(old, new) if c["qualname"] == name)
    job, _ = engine.build_job(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change, {"seconds": 2})
    return job


def judged(job, call_input, tag="s"):
    from tq.claimcheck import runtime
    worlds = (runtime.World(job["old"], tag + "o"), runtime.World(job["new"], tag + "n"), runtime.World(job["old"], tag + "c"))
    targets = {"old": job["target_old"], "new": job["target_new"]}
    return child.judge(*worlds, targets, call_input, 1.0)


def test_an_object_built_from_usage_notes_the_attributes_it_lacks():
    import copy
    import pickle
    import types
    from tq.claimcheck import runtime
    world = runtime.World(job_for(AREA_OLD, AREA_NEW, "describe")["old"], "u1")
    shape = world.materialize(types.SimpleNamespace(width=2, height=[1]))
    assert type(shape) is runtime.StandIn and isinstance(shape, types.SimpleNamespace)
    # It shows, compares, copies and pickles as a types.SimpleNamespace.
    assert repr(shape) == "namespace(width=2, height=[1])" and runtime.type_name(shape) == "types.SimpleNamespace"
    assert child.to_src(shape) == "types.SimpleNamespace(width=2, height=[1])"
    assert shape == types.SimpleNamespace(width=2, height=[1]) and repr(type(shape)) == "<class 'types.SimpleNamespace'>"
    del runtime.MISSES[:]
    for clone in (copy.copy(shape), copy.deepcopy(shape), pickle.loads(pickle.dumps(shape))):
        assert type(clone) is runtime.StandIn and clone == shape
    assert copy.deepcopy(shape).height is not shape.height
    assert runtime.MISSES == []
    # What it lacks, however code under test looks for it, is noted; the checker's own looks are not.
    assert not hasattr(shape, "__next__") and getattr(type(shape), "area", None) is None and runtime.MISSES == []
    runtime.RECORDING[0] += 1
    try:
        assert getattr(shape, "colour", None) is None and not hasattr(shape, "label")
        with pytest.raises(AttributeError, match="^'types.SimpleNamespace' object has no attribute 'area'$") as raised:
            shape.area()
        assert runtime.stand_in_error(raised.value) == ("attribute", "area")
        with pytest.raises(AttributeError, match="^'types.SimpleNamespace' object has no attribute 'gone'$"):
            del shape.gone
        assert getattr(type(shape), "perimeter", None) is None
    finally:
        runtime.RECORDING[0] -= 1
    assert runtime.MISSES == ["colour", "label", "area", "gone", "perimeter"]


def test_an_attribute_only_the_new_version_looks_for_sets_the_input_aside(tmp_path):
    import types
    job = job_for(AREA_OLD, AREA_NEW, "describe")
    old, new, tier, kind = judged(job, {"args": [types.SimpleNamespace(width=8, height=9)], "kwargs": {}, "self": None})
    assert (tier, kind) == ("excluded", child.STAND_IN_MISS) and new.missed == ("area",) and old.missed == ()
    # Looked for in vain by both versions: compared as usual.
    both = swap(AREA_NEW, "if shape.area() > 50:", "if getattr(shape, 'area', None) or shape.width * shape.height > 50:")
    old_both = swap(AREA_OLD, "if shape.width", "if getattr(shape, 'area', None) or shape.width")
    _, _, tier, _ = judged(job_for(old_both, swap(both, '"small"', '"tiny"'), "describe"),
                           {"args": [types.SimpleNamespace(width=1, height=2)], "kwargs": {}, "self": None}, "t")
    assert tier == "strong"
    # A repro script makes the same objects and sets the same input aside.
    result = {"path": "m.py", "qualname": "describe", "counterexample": {
        "call": "describe(types.SimpleNamespace(width=8, height=9))", "class": "new raises", "old": {}, "new": {},
        "input": {"args": ["types.SimpleNamespace(width=8, height=9)"], "kwargs": {}, "self": None}}}
    script = tmp_path / "repro.py"
    script.write_text(repro.script(job, result))
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0 and "no difference found on this input (excluded)" in run.stdout, run.stdout + run.stderr


def test_a_helper_folded_into_a_property_is_not_a_counterexample():
    # The old version reads first and last through a helper; the new one reads a property every real User has.
    old = """
        class User:
            def __init__(self, first: str, last: str):
                self.first = first
                self.last = last

        def _display_name(user):
            return f"{user.first} {user.last}".strip()

        def greet(user) -> str:
            return "Hello, " + _display_name(user)
        """
    new = swap(swap(old, "                self.last = last\n",
                    "                self.last = last\n\n            @property\n            def display_name(self) -> str:\n"
                    "                return f\"{self.first} {self.last}\".strip()\n"),
               'return "Hello, " + _display_name(user)', 'return "Hello, " + user.display_name')
    result = check(old, new, "greet")
    assert result["status"] == "unknown" and "display_name" in result["reason"], result.get("counterexample") or result
    assert result["missed_attributes"] == ["display_name"] and result["excluded"] == {child.STAND_IN_MISS: result["counts"]["examples"]}
    # The same refactor without the helper (the old version reads the attributes itself).
    result = check(AREA_OLD, AREA_NEW, "describe")
    assert result["status"] == "unknown" and result["missed_attributes"] == ["area"], result


def test_a_difference_on_attributes_both_versions_read_is_still_found(tmp_path):
    new = swap(AREA_OLD, 'return "small"', 'return "tiny" if shape.height * shape.width < 10 else "small"')
    found, _ = counterexample(check(AREA_OLD, new, "describe"), tmp_path)
    assert "SimpleNamespace(" in found["call"]


ASYNC_AREA_OLD = """
    import asyncio

    class Gallery:
        async def describe(self, shape) -> str:
            await asyncio.sleep(0)
            if shape.width * shape.height > 50:
                return "large"
            return "small"
    """
ASYNC_AREA_NEW = swap(ASYNC_AREA_OLD, "if shape.width * shape.height > 50:", "if shape.area() > 50:")


def test_an_async_method_meets_objects_built_from_usage_as_a_plain_one_does(tmp_path):
    # An async method's calls run in an event loop of their own (runtime.call_chain): what its coroutine does with
    # an object built from the old version's usage is noted there as in a plain call.  The attribute only the new
    # version looks for sets the input aside (no tier A), and a difference on what both versions read is found.
    from tq.claimcheck import runtime
    result = check(ASYNC_AREA_OLD, ASYNC_AREA_NEW, "Gallery.describe")
    assert result["status"] == "unknown" and result["missed_attributes"] == ["area"], result.get("counterexample") or result
    new = swap(ASYNC_AREA_OLD, 'return "small"', 'return "tiny" if shape.height * shape.width < 10 else "small"')
    found, _ = counterexample(check(ASYNC_AREA_OLD, new, "Gallery.describe"), tmp_path)
    assert "SimpleNamespace(" in found["call"] and found["class"].startswith("value"), found
    # In this process too, and in a chain of two calls (an earlier call first): what the earlier call did with
    # the objects counts for the call after it, as for a plain function (child.carry).  Nothing stays noted after.
    job = job_for(ASYNC_AREA_OLD, ASYNC_AREA_NEW, "Gallery.describe")
    gallery = runtime.Construct("m", "Gallery")
    old, new, tier, kind = judged(job, {"args": [types_namespace(width=8, height=9)], "kwargs": {}, "self": gallery}, "a1")
    assert (tier, kind) == ("excluded", child.STAND_IN_MISS) and new.missed == ("area",) and old.missed == (), (tier, kind)
    worlds = (runtime.World(job["old"], "a2o"), runtime.World(job["new"], "a2n"), runtime.World(job["old"], "a2c"))
    targets = {"old": job["target_old"], "new": job["target_new"]}
    later = {"args": [types_namespace(width=1, height=2, area=lambda: 2)], "kwargs": {}, "self": gallery}
    earlier = {"args": [types_namespace(width=8, height=9)], "kwargs": {}, "self": gallery}
    old, new, tier, kind = child.judge(*worlds, targets, later, 1.0, before=earlier)
    assert (tier, kind) == ("excluded", child.STAND_IN_MISS) and new.missed == ("area",), (tier, kind, new.missed)
    assert runtime.RECORDING[0] == 0


FINALIZER = """
    import asyncio

    class Ticket:
        def __init__(self, shape, names):
            self.shape = shape
            self.names = names
            self.me = self          # a cycle: only the collector frees it, after an async run
        def __del__(self):
            print("closing", *[getattr(self.shape, name) for name in self.names])

    async def measure(shape) -> int:
        Ticket(shape, ("width",))
        await asyncio.sleep(0)
        return shape.width + shape.height

    def measure_now(shape) -> int:
        ticket = Ticket(shape, ("width",))
        ticket.me = None            # freed in the call, as its last reference goes
        del ticket
        return shape.width + shape.height
    """
FINALIZER_ASYNC = swap(FINALIZER, 'Ticket(shape, ("width",))\n        await', 'Ticket(shape, ("width", "colour"))\n        await')
FINALIZER_NOW = swap(FINALIZER, 'ticket = Ticket(shape, ("width",))', 'ticket = Ticket(shape, ("width", "colour"))')


def test_an_attribute_a_finalizer_looks_for_in_vain_sets_the_input_aside(monkeypatch):
    # A finalizer cannot raise: Python reports its error and goes on.  An attribute it looks for in vain on an object
    # built from usage is then an error of the object's doing that the code did not handle, as when a call raises
    # it, and the input is set aside: whether the finalizer runs in the call or in the collection that ends an async
    # run (where a difference in what it printed would otherwise be dropped as resting on a fallback of the code's).
    from tq.claimcheck import runtime
    # The checker's unraisable-exception hook, as the search and the repro script have it (runtime.quiet_unraisable),
    # in front of one that reports as Python does, to the run's standard error (not pytest's, which keeps reports).
    import traceback

    def python_hook(unraisable):
        print(f"Exception ignored in: {unraisable.object!r}", file=sys.stderr)
        traceback.print_exception(unraisable.exc_type, unraisable.exc_value, unraisable.exc_traceback, file=sys.stderr)
    monkeypatch.setattr(runtime, "_PREVIOUS_HOOK", [python_hook])
    monkeypatch.setattr(sys, "unraisablehook", runtime._unraisable)
    monkeypatch.setattr(sys, "__unraisablehook__", runtime._unraisable)
    shape = {"args": [types_namespace(width=6, height=6)], "kwargs": {}, "self": None}
    for name, new_text, tag in (("measure", FINALIZER_ASYNC, "fa"), ("measure_now", FINALIZER_NOW, "fn")):
        old, new, tier, kind = judged(job_for(FINALIZER, new_text, name), shape, tag)
        assert (tier, kind) == ("excluded", child.STAND_IN_MISS), (name, tier, kind)
        assert new.stand_in == ("attribute", "colour") and old.stand_in is None, (name, new.stand_in, old.stand_in)
    result = check(FINALIZER, FINALIZER_ASYNC, "measure")
    assert result["status"] == "unknown" and result["missed_attributes"] == ["colour"], result.get("counterexample") or result
    assert set(result["excluded"]) == {child.STAND_IN_MISS}, result["excluded"]
    # Looked for with a fallback of its own, it is the code's doing: compared, as anywhere else.
    handled = FINALIZER.replace("getattr(self.shape, name)", "getattr(self.shape, name, '?')")
    old, new, tier, kind = judged(job_for(handled, swap(handled, 'ticket = Ticket(shape, ("width",))',
                                                        'ticket = Ticket(shape, ("width", "colour"))'), "measure_now"), shape, "fh")
    assert tier == "strong" and new.stand_in is None and child.soft_misses(old, new) == ["colour"], (tier, kind)
    assert runtime.RECORDING[0] == 0
    # What later runs of the copies left in cycles (the probes' calls) is freed here, while the checker's hook is
    # the one that reports it, and to a stream of the test's own.
    import contextlib
    import gc
    import io
    del old, new
    with contextlib.redirect_stderr(io.StringIO()):
        gc.collect()


def test_an_object_built_from_usage_notes_what_only_a_class_defines():
    # str(), len(), ==, hash() and the like never ask the object for an attribute: the object notes them itself,
    # and meets them exactly as a types.SimpleNamespace does.
    import types
    from tq.claimcheck import runtime
    world = runtime.World(job_for(AREA_OLD, AREA_NEW, "describe")["old"], "u2")
    shape, plain = world.materialize(types.SimpleNamespace(width=2)), types.SimpleNamespace(width=2)

    def outcome(action, obj):
        try:
            return ("returned", repr(action(obj)))
        except Exception as error:
            return ("raised", type(error), str(error))
    actions = {"str()": str, "repr()": repr, "format()": lambda o: f"{o}!", "format() with a spec": lambda o: format(o, "x"),
               "bool()": bool, "==": lambda o: o == plain, "len()": len, "iter()": iter, "in": lambda o: 1 in o,
               "hash()": hash, "[]": lambda o: o["width"], "int()": int, "with": runtime._with, "dir()": dir,
               "isinstance": lambda o: isinstance(o, (int, str))}
    del runtime.MISSES[:], runtime.USES[:]
    for name, action in actions.items():   # the checker's own: nothing is noted
        assert outcome(action, shape) == outcome(action, plain), name
    assert runtime.MISSES == [] and runtime.USES == [] and not runtime.REFUSALS
    runtime.RECORDING[0] += 1
    try:
        for name, action in actions.items():
            del runtime.USES[:]
            seen = outcome(action, shape)
            assert seen == outcome(action, plain) and runtime.USES, name
            if seen[0] == "raised":   # an error of the object's doing, told apart from the code's own
                try:
                    action(shape)
                except Exception as error:
                    assert runtime.stand_in_error(error) == ("operation", runtime.USES[-1]), name
        # Operators Python itself refuses: the same error, named for the object built from usage.
        with pytest.raises(TypeError) as raised:
            shape + 1
        with pytest.raises(TypeError) as real:
            plain + 1
        assert runtime.USES[-1] == "+" and runtime.stand_in_error(raised.value) == ("operation", "an operator")
        assert runtime.stand_in_error(real.value) is None
        # Two of them ordered (sorted, max): a types.SimpleNamespace compares their attribute dicts and fails, a
        # failure of the objects' doing; the same for one unpacked with ** (not a mapping).
        other = world.materialize(types.SimpleNamespace(width=3))
        for action, operation in ((lambda: sorted([shape, other]), "<"), (lambda: max(shape, other), ">"),
                                  (lambda: dict(**shape), "an operation")):
            with pytest.raises(TypeError) as raised:
                action()
            assert runtime.stand_in_error(raised.value) == ("operation", operation)
        with pytest.raises(TypeError) as real:
            sorted([plain, types.SimpleNamespace(width=3)])
        assert runtime.stand_in_error(real.value) is None
    finally:
        runtime.RECORDING[0] -= 1


SIZE_OLD = """
    class Basket:
        def __init__(self, items):
            self.items = list(items)

        def __len__(self):
            return len(self.items)

        def __bool__(self):
            return bool(self.items)

    def is_big(basket) -> bool:
        return len(basket.items) > 3

    def status(basket) -> str:
        return "full" if basket.items else "empty"
    """
SIZE_NEW = swap(swap(SIZE_OLD, "return len(basket.items) > 3", "return len(basket) > 3"),
                'return "full" if basket.items else "empty"', 'return "full" if basket else "empty"')


def test_a_difference_that_rests_on_what_only_a_class_defines_is_set_aside():
    import types
    # len() on the object: refused as a types.SimpleNamespace refuses it, which no real Basket does.
    job = job_for(SIZE_OLD, SIZE_NEW, "is_big")
    old, new, tier, kind = judged(job, {"args": [types.SimpleNamespace(items=[1])], "kwargs": {}, "self": None}, "z1")
    assert (tier, kind) == ("excluded", child.STAND_IN_PROTOCOL) and new.stand_in == ("operation", "len()"), (tier, kind)
    # Its truth value: the object answers as a types.SimpleNamespace does (true), a real empty Basket would not.
    job = job_for(SIZE_OLD, SIZE_NEW, "status")
    old, new, tier, kind = judged(job, {"args": [types.SimpleNamespace(items=[])], "kwargs": {}, "self": None}, "z2")
    assert (tier, kind) == ("excluded", child.STAND_IN_PROTOCOL) and new.uses == ("bool()",) and old.uses == ()
    # Where the versions agree on an input the old version returned on, the input counts.
    _, _, tier, _ = judged(job, {"args": [types.SimpleNamespace(items=[1])], "kwargs": {}, "self": None}, "z3")
    assert tier == "same"
    # A whole check: nothing to compare, and the report says why.
    helper = """
        def _name(user):
            return user.name

        def greet(user) -> str:
            return "Hello, " + _name(user)
        """
    result = check(helper, swap(helper, "_name(user)\n", "str(user)\n"), "greet")
    assert result["status"] == "unknown" and "str()" in result["reason"], result.get("counterexample") or result
    assert set(result["excluded"]) == {child.STAND_IN_PROTOCOL} and result["stand_in_operations"] == ["str()"]


def test_the_checkers_own_reading_of_a_result_notes_nothing():
    # The new version returns the object wrapped in an adapter that hands on attribute reads: reading the result
    # (is it an iterator? what does it hold?) goes through the adapter to the object, and is not the code's doing.
    import types
    old = """
        class Adapter:
            def __init__(self, obj):
                self._obj = obj

            def __getattr__(self, name):
                return getattr(self._obj, name)

        def pick(item):
            if item.enabled:
                return item
            return None
        """
    job = job_for(old, swap(old, "return item\n", "return Adapter(item)\n"), "pick")
    old, new, tier, kind = judged(job, {"args": [types.SimpleNamespace(enabled=True)], "kwargs": {}, "self": None}, "z4")
    assert tier == "strong", (tier, kind)
    assert (old.missed, new.missed, old.uses, new.uses, old.stand_in, new.stand_in) == ((), (), (), (), None, None)


def test_an_attribute_the_new_version_handles_itself_leaves_the_input_compared_with_a_caveat(tmp_path):
    old = """
        def cost(line) -> int:
            return line.price * line.qty
        """
    new = """
        def cost(line) -> int:
            discount = getattr(line, "discount", 0)
            return line.price * line.qty - discount + 1
        """
    result = check(old, new, "cost")
    found, _ = counterexample(result, tmp_path)
    assert result["tier"] == "B" and found["soft_missed"] == ["discount"], result
    assert ("the new version looked for attributes the generated objects lack (discount) and used its own fallback; "
            "real objects may have them") in result["caveats"]
    # The same in a type-level look-up the code checks itself (getattr(type(obj), name, None)).
    job = job_for(AREA_OLD, swap(AREA_NEW, "if shape.area() > 50:", "if getattr(type(shape), 'area', None) is None:\n"
                                 "            raise TypeError('needs area()')\n        if shape.area() > 50:"), "describe")
    old_outcome, new_outcome, tier, _ = judged(job, {"args": [types_namespace(width=8, height=9)], "kwargs": {}, "self": None}, "z5")
    assert tier == "strong" and child.soft_misses(old_outcome, new_outcome) == ["area"] and new_outcome.stand_in is None


def types_namespace(**attributes):
    import types
    return types.SimpleNamespace(**attributes)


# -- 10. inference kept per function, and files the tree walks cannot finish ----------------------

SHARED = """
    class Settings:
        def __init__(self, name: str, retries: int, owner: "Owner"):
            self.name, self.retries, self.owner = name, retries, owner

    class Owner:
        def __init__(self, email: str, team: str = ""):
            self.email, self.team = email, team

    def first(settings: Settings) -> str:
        return settings.name

    def second(settings: Settings, owner: Owner) -> int:
        return settings.retries + len(owner.email)

    def third(items: dict[str, Settings], key: str) -> str:
        return items[key].owner.team
    """


def test_inference_is_kept_per_function_and_gives_the_same_specs(monkeypatch):
    tree = ast.parse(textwrap.dedent(SHARED))
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    alone = [infer.function_params(f, infer.Context("m", tree)) for f in functions]   # a context each: nothing kept
    calls = []
    inner = infer._function_params
    monkeypatch.setattr(infer, "_function_params", lambda *a: calls.append((id(a[0]), a[2], a[3])) or inner(*a))
    context = infer.Context("m", tree)
    shared = [infer.function_params(f, context) for f in functions]
    assert shared == alone
    # Each function is inferred once per depth it is met at, however many parameters name its class: Settings is
    # the hint of `first` and of `second`.
    settings_init = tree.body[0].body[0]
    assert len(calls) == len(set(calls)) and calls.count((id(settings_init), True, 1)) == 1, calls
    # What a caller gets is its own copy: changing it changes nothing kept.
    shared[0][0]["spec"]["params"].clear()
    assert infer.function_params(functions[0], context) == alone[0]


def test_a_constructor_that_leads_back_to_itself_stops_at_once():
    source = textwrap.dedent("""
        class A:
            def __init__(self, other):
                if isinstance(other, B):
                    self.other = other

        class B:
            def __init__(self, other):
                if isinstance(other, A):
                    self.other = other

        def use(a: A) -> int:
            return 1
        """)
    tree = ast.parse(source)
    function = tree.body[-1]
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(100000)   # without the check, this recursion would run until the interpreter's limit
    try:
        started = time.monotonic()
        with pytest.raises(RecursionError):
            infer.function_params(function, infer.Context("m", tree))
        assert time.monotonic() - started < 5
    finally:
        sys.setrecursionlimit(limit)
    # The engine turns that into an unknown result for the function, as before.
    new = swap(source, "return 1", "return 2")
    result = check(source, new, "use")
    assert result["status"] == "unknown" and result["reason"] == "slicing recursion limit", result


def test_a_function_nested_too_deeply_leaves_the_rest_of_the_file_checked():
    chain = "def classify(x):\n    if x == 0:\n        return 0\n" + "".join(
        f"    elif x == {i}:\n        return {i}\n" for i in range(1, 400)) + "    return -1\n"
    small = "\n\ndef double(x: int) -> int:\n    return x * 2\n"
    old = chain + small
    new = chain + small.replace("x * 2", "x + x")
    results = engine.check_file(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", budget=BUDGET)
    assert [(r["qualname"], r["status"]) for r in results] == [("double", "no_difference")], results
    # When the deep function itself changed: it is not checked, and says why; the rest still is.
    changed = chain.replace("return 7\n", "return 70\n") + small.replace("x * 2", "x + x")
    results = {r["qualname"]: r for r in engine.check_file(DictTree({"m.py": old}), DictTree({"m.py": changed}), "m.py",
                                                            budget=BUDGET)}
    assert results["double"]["status"] == "no_difference"
    assert results["classify"]["status"] == "not_compared" and results["classify"]["change"] == "unparsable"
    assert "nested too deeply" in results["classify"]["reason"]
    from tq.claimcheck import cli, functions
    assert "NOT CHECKED  m.py::classify" in cli_text(results.values())
    assert "classify" in cli.markdown_report(list(results.values()), "no behavior change")
    # A module-level statement nested as deeply (a sum of 1000 terms): the names it binds are still compared.
    deep_value = "LIMIT = " + " + ".join(["1"] * 1000) + "\n"
    rows = functions.changes(deep_value + small, deep_value.replace("+ 1\n", "+ 2\n") + small)
    assert [(r["qualname"], r["status"]) for r in rows] == [("LIMIT", "uncovered")], rows
    assert functions.changes(deep_value + small, deep_value + small) == []


def test_a_file_python_cannot_parse_for_its_nesting_is_reported_and_the_rest_checked(tmp_path, capsys):
    # A sum of 30,000 terms: the parser itself runs out of recursion (or memory); a chain of 10,000 minus signs
    # overflows its stack (MemoryError).  Either file is reported as not parsed, and the other files keep their
    # results: the command does not end in an internal error.
    from tq.claimcheck import cli, functions
    for deep in ("X = " + "+".join(["2"] * 30000) + "\n", "Y = " + "-" * 10000 + "2\n"):
        rows = functions.changes(deep, deep.replace("2\n", "3\n"))
        assert [(r["qualname"], r["status"]) for r in rows] == [(None, "unparsable")], rows
        assert rows[0]["reason"].startswith("the file could not be parsed"), rows
    repo = tmp_path / "repo"
    repo.mkdir()
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True)
    run("init", "-q")
    (repo / "a.py").write_text("def clamp(x: int, lo: int, hi: int) -> int:\n    return max(lo, min(x, hi))\n")
    (repo / "big.py").write_text("X = " + "+".join(["2"] * 30000) + "\n")
    run("add", ".")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "one")
    (repo / "a.py").write_text("def clamp(x: int, lo: int, hi: int) -> int:\n    return min(hi, max(x, lo))\n")
    (repo / "big.py").write_text("X = " + "+".join(["2"] * 30000) + "+3\n")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "two")
    capsys.readouterr()
    status = cli.main(["--repo", str(repo), "--no-sandbox", "--markdown", str(tmp_path / "report.md"),
                       "--repro-dir", str(tmp_path / "repro")])
    shown = capsys.readouterr().out
    assert status in (0, 1), shown
    assert "NOT CHECKED  big.py" in shown and "nested too deeply for Python to parse" in shown, shown
    assert "a.py::clamp" in shown, shown
    report = (tmp_path / "report.md").read_text()
    assert "`big.py`" in report and "clamp" in report, report


def cli_text(results):
    import io
    from tq.claimcheck import cli
    out = io.StringIO()
    cli.report(list(results), "", out=out)
    return out.getvalue()


# -- what stays as it was ------------------------------------------------------------------------

def test_specs_and_strategies_without_the_new_features_are_unchanged():
    seeds = {"ints": [1], "floats": [], "strs": ["a"]}
    base = strategies.texts(seeds)
    assert strategies.extended(base, {"t": "str"}, seeds) is base
    assert strategies.extended(base, {"t": "str", "pathlike": True}, seeds) is base     # no folder on offer
    plain = {"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}}
    usage = infer.Usage("x")
    assert infer.added(plain, usage, "x", hinted=True) is plain
    union = {"t": "union", "of": [{"t": "none"}, {"t": "int"}]}
    assert infer.added(union, usage, "value", hinted=False) is union
    assert repro.names_fixture({"fixture": "/r"}, {"input": {"args": ["1"], "kwargs": {}, "self": None}}) is None


# -- a more ordinary input than the smallest (ordinary.py, child.Search.ordinary_input, engine.show_ordinary) --------

SHOUT_OLD = "def shout(text: str) -> str:\n    return text.upper() + '!'\n"
SHOUT_NEW = "def shout(text: str) -> str:\n    return text.upper() + '!!'\n"


def test_a_difference_any_string_shows_is_shown_on_an_ordinary_string(tmp_path):
    result = check(SHOUT_OLD, SHOUT_NEW, "shout")
    counterexample(result, tmp_path)   # (the repro script is the shown input's, and runs on its own)
    found = result["counterexample"]
    assert result["tier"] == "A" and result["caveats"] == [] and found["call"] == "shout('hello')", found
    assert "'hello'" in result["repro"]["script"] and result["ordinary_input"]["outcome"] == "shown", result
    smallest = found["minimal_input"]
    assert smallest["call"] == "shout('')" and smallest["input"] == {"args": ["''"], "kwargs": {}, "self": None}, smallest
    assert smallest["repro"]["reproduced"] and len(smallest["repro"]["runs"]) == 2, smallest
    assert smallest["old"] == {"kind": "return", "value": "'!'"} and found["old"] == {"kind": "return", "value": "'HELLO!'"}
    text = cli_text([result])
    assert "call:  shout('hello')  (the most ordinary input found that shows this difference)" in text, text
    assert "smallest input found: shout('')" in text, text
    from tq.claimcheck import cli
    comment = cli.markdown_report([result], "refactor: no behavior change")
    assert "`shout('hello')`<br>smallest: `shout('')`" in comment and cli.ORDINARY_NOTE in comment, comment
    assert sum(1 for _ in cli.repro_runs(result)) == 4   # the shown input's two runs and the smallest one's


def test_a_difference_only_the_empty_string_shows_keeps_it(tmp_path):
    old = "def label(text: str) -> str:\n    return text or 'none'\n"
    new = "def label(text: str) -> str:\n    return text or 'unnamed'\n"
    result = check(old, new, "label")
    counterexample(result, tmp_path)
    found = result["counterexample"]
    assert found["call"] == "label('')" and "minimal_input" not in found and result["tier"] == "A", found
    tried = result["ordinary_input"]
    assert tried["outcome"] == "no other input tried showed the same difference", tried
    assert tried["tried"] == len(ordinary.TEXT) and tried["kept"] == 0, tried   # every word, none kept
    assert "smallest" not in cli_text([result])


def test_an_empty_dict_gives_way_to_one_with_the_key_the_code_reads():
    old = """
    def heading(note: dict) -> str:
        return "-" * 10 + " " + str(note.get("title", "untitled"))
    """
    result = check(old, old.replace('"-" * 10', '"=" * 10'), "heading")
    found = result["counterexample"]
    assert found["call"] == "heading({'title': 'red'})" and found["minimal_input"]["call"] == "heading({})", found
    assert result["tier"] == "A" and result["repro"]["reproduced"], result


def test_an_empty_list_gives_way_to_typical_items_and_an_empty_item_to_a_trailing_comma():
    old = "def total(prices: list[int]) -> int:\n    return sum(prices) + 1\n"
    found = check(old, old.replace("+ 1", "+ 2"), "total")["counterexample"]
    assert found["call"] == "total([1, 2])" and found["minimal_input"]["call"] == "total([])", found
    old = "def split_tags(text: str) -> list:\n    return [part.strip() for part in text.split(',')]\n"
    new = "def split_tags(text: str) -> list:\n    return [part.strip() for part in text.split(',') if part.strip()]\n"
    result = check(old, new, "split_tags")
    found = result["counterexample"]
    assert found["call"] == "split_tags('red, green,')" and found["minimal_input"]["call"] == "split_tags('')", found
    assert found["old"]["value"] == "['red', 'green', '']" and found["new"]["value"] == "['red', 'green']", found


def test_the_input_shown_is_the_same_on_every_run():
    old = """
    def describe(name: str, count: int, tags: list[str]) -> str:
        return f"{name}: {count} ({', '.join(tags)})"
    """
    new = old.replace('f"{name}: {count}', 'f"{name} - {count}')
    first, second = (check(old, new, "describe") for _ in range(2))
    for result in (first, second):
        found = result["counterexample"]
        assert found["call"] == "describe('hello', 2, ['red', 'green'])", found
        assert found["minimal_input"]["call"].endswith(", 0, [])"), found   # (the search's own: a str from the code)
    assert first["counterexample"]["minimal_input"] == second["counterexample"]["minimal_input"]
    assert first["ordinary_input"] == dict(second["ordinary_input"], seconds=first["ordinary_input"]["seconds"])
    assert first["repro"]["sha256"] == second["repro"]["sha256"]


def test_an_equivalent_pair_has_no_counterexample_to_make_ordinary():
    result = check(SHOUT_OLD, SHOUT_OLD.replace("text.upper() + '!'", "f'{text.upper()}!'"), "shout")
    no_difference(result)
    assert "ordinary_input" not in result and "counterexample" not in result, result


def test_the_search_for_a_more_ordinary_input_stops_after_its_seconds():
    old = """
    import time


    def label(text: str) -> str:
        if len(text) >= 5:
            time.sleep(0.6)   # each word tried costs 1.2 seconds (the old and the new version)
        return text or "none"
    """
    result = check(old, old.replace('"none"', '"unnamed"'), "label")
    assert result["status"] == "counterexample" and result["counterexample"]["call"] == "label('')", result
    tried = result["ordinary_input"]
    assert 1 <= tried["tried"] < len(ordinary.TEXT) and tried["kept"] == 0, tried
    assert tried["seconds"] < ordinary.SECONDS + 3, tried


def test_a_more_ordinary_input_is_shown_only_when_its_repro_script_reproduces_it_with_the_same_grade(monkeypatch):
    def result():
        return {"status": "counterexample", "tier": "A", "caveats": [], "ordinary_input": {"tried": 3, "kept": 1},
                "repro": {"script": "smallest", "sha256": "s1", "runs": [{"ran": True}] * 2, "reproduced": True},
                "counterexample": {"call": "f('')", "input": {"args": ["''"]}, "old": 1, "new": 2, "provenance": "generated"}}
    record = {"script": "ordinary", "sha256": "s2", "runs": [{"ran": True}] * 2, "reproduced": True}
    graded = ("A", [], "generated")
    for reproduced, grade, shown in ((True, graded, True), (False, graded, False), (True, ("B", ["a caveat"], "generated"), False)):
        found = result()
        monkeypatch.setattr(engine, "confirm_by_script", lambda job, shown, claim, sandboxed: (dict(record, reproduced=reproduced), []))
        engine.show_ordinary({}, found, {"call": "f('hello')", "input": {"args": ["'hello'"]}, "old": 3, "new": 4}, "", True,
                             True, None, False, lambda counterexample, runs, imports, incomplete: grade)
        assert found["tier"] == "A" and found["caveats"] == [], found   # (never a change of grade)
        if shown:
            assert found["counterexample"]["call"] == "f('hello')" and found["repro"]["script"] == "ordinary", found
            assert found["counterexample"]["minimal_input"] == {"call": "f('')", "input": {"args": ["''"]}, "old": 1, "new": 2,
                                                                "repro": {"sha256": "s1", "runs": [{"ran": True}] * 2, "reproduced": True}}
            assert found["ordinary_input"] == {"tried": 3, "kept": 1, "outcome": "shown"}, found
        else:
            assert found["counterexample"]["call"] == "f('')" and found["repro"]["script"] == "smallest", found
            assert "minimal_input" not in found["counterexample"] and found["ordinary_input"]["call"] == "f('hello')", found
            assert found["ordinary_input"]["outcome"].startswith("not shown: "), found
    found = result()   # no repro script ran for the smallest input: none runs for the other one
    engine.show_ordinary({}, found, {"call": "f('hello')"}, "", True, False, None, False, None)
    assert found["counterexample"]["call"] == "f('')" and found["ordinary_input"]["outcome"].startswith("not shown: "), found


def test_substitutes_keep_the_kind_and_are_more_ordinary():
    cases = [("", {"t": "str"}), (",", {"t": "str"}), (0, {"t": "int"}), (-7, {"t": "int"}), (-0.0, {"t": "float"}),
             (b"", {"t": "bytes"}), ([], {"t": "list", "of": {"t": "int"}}), ([0, 0, -1], {"t": "list", "of": {"t": "int"}}),
             ((), {"t": "tuple", "of": {"t": "str"}, "variadic": True}), (("", 0), {"t": "tuple", "of": [{"t": "str"}, {"t": "int"}]}),
             (set(), {"t": "set", "of": {"t": "str"}}), (frozenset({0}), {"t": "frozenset", "of": {"t": "int"}}),
             ({}, {"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}}), ({"": 0}, None),
             (OneShot([]), {"t": "list", "of": {"t": "int"}, "abc": "Iterator"})]
    for value, spec in cases:
        found = ordinary.substitutes(value, spec)
        assert found, (value, spec)
        for item in found:
            assert type(item) is type(value), (value, item)
            assert ordinary.score({"args": [item]}) < ordinary.score({"args": [value]}), (value, item)
    assert ordinary.substitutes(",", {"t": "str"})[-2:] == ["red,", ", blue"]
    assert ordinary.substitutes("", {"t": "str", "pathlike": True})[0] == "report.txt"
    assert ordinary.substitutes([0, 0, -1], {"t": "list", "of": {"t": "int"}}) == [[1, 1, 2]]   # equal ones stay equal
    keys = {"t": "dict", "k": {"t": "str"}, "v": {"t": "scalar"}, "keys": ["author", "title", "year"]}
    assert ordinary.substitutes({}, keys)[0] == {"author": "red", "title": "green"}
    typed = {"t": "dict", "fields": {"id": {"t": "int"}, "name": {"t": "str"}, "note": {"t": "str"}}, "required": ["id", "name"]}
    assert ordinary.substitutes({}, typed)[0] == {"id": 1, "name": "green"}
    assert ordinary.substitutes([float("nan"), 0.0], {"t": "list", "of": {"t": "float"}})[0][1] == 2.5   # NaN stays
    for value, spec in [(True, {"t": "bool"}), (None, None), ("csv", {"t": "literal", "values": ["csv", "json"]}),
                        (float("nan"), {"t": "float"}), ("\x00", {"t": "str"})]:   # (they stay as they are)
        assert ordinary.substitutes(value, spec) == [], (value, spec)


def test_the_score_counts_edge_values_then_empty_ones_then_zeros_then_odd_text_then_sizes():
    score = lambda *args: ordinary.score({"args": list(args), "kwargs": {}, "self": None})
    order = [score("hello"), score("a"), score("ß"), score(0), score(""), score(float("nan"))]
    assert order == sorted(order) and len(set(order)) == len(order), order
    assert score("red, green,") == score("hello") == ordinary.ZERO
    assert score([]) > score([1, 2, 3]) and score([1, 2, 3, 4, 5]) > score([1, 2, 3])
    assert score(12345) > score(1234) == ordinary.ZERO and score(-1) > score(1)
    assert score({}) > score({"title": "red"}) and score(None) > score(True) == ordinary.ZERO


# -- where each argument's kind comes from (tier A needs it to come from what the code declares) ------------------

def params_of(source, name, method=False):
    tree = ast.parse(textwrap.dedent(source))
    context = infer.Context("m", tree)
    node = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)
    return {p["name"]: p for p in infer.function_params(node, context, method=method)}


def test_parameters_say_what_their_kind_was_inferred_from():
    """Usage says which uses gave the kind; a literal comparison or an isinstance check declares it; a hint is kept
    as written, also one the checker could not use (its spec marks the part it could not build)."""
    used = params_of("def f(title, s, n):\n    m = len(title)\n    return s.split(','), n + 1", "f")
    assert used["title"]["source"] == "usage" and used["title"]["inferred_from"] == ["passing it to len()"], used
    assert used["s"]["inferred_from"] == ["calling its method split()"] and "declared_by" not in used["s"], used
    assert used["n"]["inferred_from"] == ["arithmetic with the literal 1"], used
    compared = params_of("def f(mode):\n    return mode == 'fast'", "f")["mode"]
    assert compared["declared_by"] == "comparison" and "inferred_from" not in compared, compared
    checked = params_of("def f(x):\n    if isinstance(x, str):\n        return x.strip()\n    return x", "f")["x"]
    assert checked["declared_by"] == "isinstance", checked
    combined = params_of("def f(n):\n    total = 0\n    total += n\n    return total", "f")["n"]
    assert combined.get("inferred_from") == ["the constant the code assigns to total, which it is combined with"], combined
    obj = params_of("def f(item):\n    return item.name + item.kind", "f")["item"]
    assert obj["spec"]["t"] == "obj" and obj["inferred_from"][0].startswith("the attributes it reads"), obj
    unusable = params_of("def f(rows: list['np.ndarray']): pass", "f")["rows"]
    assert unusable["source"] == "hint" and unusable["hint"] == "list['np.ndarray']", unusable
    assert unusable["spec"] == {"t": "list", "of": {"t": "any", "unusable": "np.ndarray"}}, unusable
    whole = params_of("def f(a: 'np.array'): pass", "f")["a"]
    assert whole["source"] != "hint" and whole["hint"] == "np.array", whole
    function = params_of("from typing import Callable\ndef f(g: Callable[[int], int]): pass", "f")["g"]
    assert function["spec"] == {"t": "callable", "signature": "Callable[[int], int]"}, function
    assert params_of("def f(x=None): pass", "f")["x"]["none_default"] is True


def test_input_kinds_name_each_argument_the_code_does_not_declare():
    """child.input_kinds on a counterexample's input: an argument of a declared kind gives nothing; any other says
    where its kind came from, an instance's constructor arguments too."""
    from types import SimpleNamespace

    def kinds(source, name, args, kwargs=None, call_site=False, self_spec=None, instance=None):
        params = list(params_of(source, name, method=instance is not None).values())
        return [n["text"] for n in child.input_kinds({"args": args, "kwargs": kwargs or {}, "self": instance}, params,
                                                     self_spec, call_site)]

    hinted = "def f(xs: list[int], label: str = 'a', limit=3, mode=None):\n    return mode == 'x'"
    assert kinds(hinted, "f", [[1, 2]], {"label": "b", "limit": 0}) == []
    assert kinds(hinted, "f", [[1]], {"mode": None}) == []                     # None where the default is None
    assert kinds(hinted, "f", [None]) == ["`xs` is None, which its hint `list[int]` does not allow"]
    assert kinds(hinted, "f", [[1]], {"limit": "x"}) == ["`limit` is a str, not of the kind of its default"]
    assert kinds(hinted, "f", [None], call_site=True) == [
        "`xs` is None, which its hint `list[int]` does not allow, a constant taken from a call elsewhere in the code"]
    assert kinds("def f(title):\n    return len(title)", "f", [""]) == [
        "`title` is a str, a kind inferred from passing it to len()"]
    assert kinds("def f(count): pass", "f", [3]) == ["`count` is an int, a kind inferred from its name"]
    assert kinds("def f(thing): pass", "f", [0]) == [
        "`thing` is an int, a guess: nothing in the code says what kind it takes (no type hint, default or telling use)"]
    assert kinds("def f(thing): pass", "f", [0], call_site=True) == [
        "`thing` is an int, a constant taken from a call elsewhere in the code, not a kind the function declares"]
    [text] = kinds("def f(item):\n    return item.name", "f", [SimpleNamespace(name="a")])
    assert text.startswith("`item` is an object built from how the code uses it: the attributes it reads"), text
    assert kinds("def f(rows: list['np.ndarray']): pass", "f", [[None]]) == [
        "`rows` is a list, where its hint names `np.ndarray`, which the checker could not use"]
    assert kinds("def f(rows: list['np.ndarray']): pass", "f", [[]]) == []      # no item of the unusable kind
    [text] = kinds("def f(a: 'np.array'): pass", "f", [0])
    assert text.endswith("(its hint `np.array` could not be used)"), text
    assert kinds("from typing import Callable\ndef f(g: Callable[[int], int]): pass", "f", [len]) == [
        "`g` is a stand-in function (len), not checked against the signature its hint gives (`Callable[[int], int]`)"]
    assert kinds("def f(mode):\n    return mode == 'fast'", "f", [""]) == []
    assert kinds("def f(mode):\n    return mode == 'fast'", "f", [0]) == [
        "`mode` is an int, not a kind the code compares it with a literal of"]
    assert kinds("def f(x):\n    if x is None:\n        return 0\n    return len(x)", "f", [None]) == []
    assert kinds("def f():\n    return 1", "f", []) == [] and child.input_kinds(None) == []
    box = "class Box:\n    def __init__(self, width, unit: str = 'cm'):\n        self.width = width\n    def show(self):\n        return self.width\n"
    tree = ast.parse(box)
    spec = infer.hint_spec(ast.Name("Box"), infer.Context("m", tree))
    assert spec["t"] == "class", spec
    instance = child.Construct("m", "Box", [0], {"unit": "mm"})
    assert kinds(box, "show", [], self_spec=spec, instance=instance) == [
        "`width` of `Box(...)` is an int, a kind inferred from its name"]


def test_an_argument_of_an_undeclared_kind_makes_a_counterexample_tier_b():
    """End to end: an argument whose kind came from generic use, an object built from usage, a constructor argument
    named but not hinted, a hint the checker could not use, or a constant from a call elsewhere (None for a hint that
    is not Optional) gives tier B with one caveat; the same pairs with declared kinds (a hint, a default, a literal
    the code compares with, None as the default) stay tier A."""
    def tier_b(result, words):
        assert result["status"] == "counterexample" and result["tier"] == "B", result
        [caveat] = [c for c in result["caveats"] if c.startswith(engine.INPUT_KINDS)]
        assert words in caveat, caveat
        assert len(result["caveats"]) == 1, result["caveats"]

    def tier_a(result):
        assert result["status"] == "counterexample" and result["tier"] == "A" and not result["caveats"], result

    tier_b(check("def divider(title):\n    return '=' * (40 - len(title))\n",
                 "def divider(title):\n    return '=' * (39 - len(title))\n", "divider"),
           "a kind inferred from passing it to len()")
    tier_b(check("def label(item):\n    return item.name + ':' + item.kind\n",
                 "def label(item):\n    return item.kind + ':' + item.name\n", "label"),
           "`item` is an object built from how the code uses it")
    box = '''
        class Box:
            def __init__(self, width{hint}):
                self.width = width
            def show(self) -> str:
                return "[" + " " * self.width + "]"
    '''
    tier_b(check(box.format(hint=""), swap(box.format(hint=""), '"]"', '" ]"'), "Box.show"),
           "`width` of `Box(...)` is an int, a kind inferred from its name")
    tier_a(check(box.format(hint=": int"), swap(box.format(hint=": int"), '"]"', '" ]"'), "Box.show"))
    tier_b(check("def first(rows: list['np.ndarray']):\n    return rows[0] if rows else None\n",
                 "def first(rows: list['np.ndarray']):\n    return rows[-1] if rows else None\n", "first"),
           "where its hint names `np.ndarray`, which the checker could not use")
    size = "def size(xs{hint}):\n    return len(xs or [])\n"
    changed = "def size(xs{hint}):\n    return len(xs or ()) + (xs is None)\n"
    caller = ["def main():\n    return size(None)\n"]
    tier_b(check(size.format(hint=": list"), changed.format(hint=": list"), "size", sources=caller),
           "`xs` is None, which its hint `list` does not allow, a constant taken from a call elsewhere in the code")
    tier_b(check(size.format(hint=""), changed.format(hint=""), "size", sources=caller),
           "a constant taken from a call elsewhere in the code")
    tier_a(check(size.format(hint="=None"), changed.format(hint="=None"), "size", sources=caller))
    tier_a(check("def mode(m):\n    if m == 'fast':\n        return 1\n    return 2\n",
                 "def mode(m):\n    if m == 'fast' or m == '':\n        return 1\n    return 2\n", "mode"))
    tier_a(check("def pad(text: str, width=4) -> str:\n    return text.rjust(width)\n",
                 "def pad(text: str, width=4) -> str:\n    return text.ljust(width)\n", "pad"))
