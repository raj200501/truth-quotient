"""Claim Check input generation: concrete paths, the fixture folder, dict keys, keyword-only fields, abstract and
generic bases, classes named in annotations, strings a pattern matches, and usage through helpers.

Each fix has a pair of versions that only inputs of the new kind reach: an equivalent pair, where the check must
find no difference after running the changed lines, and a differing one, where it must find a counterexample whose
repro script runs on its own."""
import ast
import json
import os
import stat
import subprocess
import sys
import textwrap
import time

import pytest

if sys.version_info < (3, 12):
    pytest.skip("Claim Check needs Python 3.12 or later (it uses sys.monitoring)", allow_module_level=True)

pytest.importorskip("hypothesis")

from tq.claimcheck import child, engine, fixture, infer, repro, sandbox, strategies   # noqa: E402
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


def run_repro(result, tmp_path, env=None, name="repro.py"):
    """The counterexample's repro script, run on its own with this Python: (exit status, output)."""
    script = tmp_path / name
    script.write_text(result["repro"]["script"])
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=180,
                         env=dict(os.environ, **(env or {})))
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


# -- 3. the fixture folder ---------------------------------------------------------------------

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


def test_fixture_folder_lets_the_check_read_files_equivalent_pair(monkeypatch):
    no_difference(check(READ_OLD, READ_NEW, "first_line"))
    # Without the folder no generated path names a file, and the old version raises on every input.
    monkeypatch.setattr(engine.fixture, "ensure", lambda: None)
    result = check(READ_OLD, READ_NEW, "first_line")
    assert result["status"] == "unknown" and "raised on every input" in result["reason"], result


def test_fixture_folder_lets_the_check_read_files_differing_pair(tmp_path):
    new = swap(READ_OLD, "readline().strip()", "readline().strip().upper()")
    found, _ = counterexample(check(READ_OLD, new, "first_line"), tmp_path)
    assert fixture.ensure() in found["call"]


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
    made = [p for p in temporary.iterdir() if p.name.startswith("claimcheck-fixture-")]
    assert made and fixture.intact(str(made[0] / fixture.NAME))
    # A script whose input does not name the folder is the same as without this feature.
    assert "make_fixture" not in check(PATH_OLD, swap(PATH_OLD, '"missing "', '"gone "'), "describe")["repro"]["script"]


def test_the_old_version_raising_on_every_input_still_means_unknown():
    old = """
        def size_of(path: str) -> int:
            raise NotImplementedError(path)
        """
    new = swap(old, "NotImplementedError(path)", "NotImplementedError('size_of: ' + path)")
    result = check(old, new, "size_of")
    assert result["status"] == "unknown" and "raised on every input" in result["reason"], result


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
        monkeypatch.setattr(engine, "keep_classes", lambda slicer, classes: (None, False))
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


def test_a_version_without_the_input_class_is_refused():
    new = swap(swap(STRING_OLD, "class Event:", "class Happening:"), '"small " + event.name', '"small: " + event.name')
    result = check(STRING_OLD, new, "handle")
    assert result["status"] == "unknown" and "the inputs need the class Event" in result["reason"], result
    assert "new version" in result["reason"]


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


def test_a_rejected_pattern_does_not_stop_the_check():
    old = """
        import re

        def odd(text: str) -> bool:
            return re.fullmatch("[\\ud800-\\udfff]+", text) is not None or text == "x"
        """
    new = swap(old, 'text == "x"', 'text in ("x",)')
    result = check(old, new, "odd")
    assert result["status"] == "no_difference", result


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


def test_usage_through_helpers_equivalent_pair():
    new = swap(HELPER_OLD, '        if area > 50:\n            return "large"\n        return "small"',
               '        return "large" if area > 50 else "small"')
    no_difference(check(HELPER_OLD, new, "describe"))


def test_usage_through_helpers_differing_pair(tmp_path):
    new = swap(HELPER_OLD, 'return "small"', 'return "little"')
    found, _ = counterexample(check(HELPER_OLD, new, "describe"), tmp_path)
    assert "SimpleNamespace(" in found["call"]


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
