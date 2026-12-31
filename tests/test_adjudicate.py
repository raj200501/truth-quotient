"""The blind adjudication packets and tally (research/studies/claim_check/adjudicate.py), on owned fixtures.

The packets come from synthetic records and a git repository built here, fetched from a local folder the way the
study runner fetches a pull request (no network).  The checks: what removes the agent's name from the pull request's
text, how each kind of outcome reads, the module-load case, what a packet leaves out, and stable ids.  The tally
checks: decisions with agreements, disagreements, third answers and unanswered packets, Cohen's kappa, and a stable
person-check subset.
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "research", "studies", "claim_check", "adjudicate.py")


def load():
    spec = importlib.util.spec_from_file_location("adjudicate", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


adj = load()


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def write(folder, files):
    for path, text in files.items():
        full = os.path.join(folder, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)


UTIL_OLD = '''"""Small helpers."""
import sys

UNITS = {"b": 1, "kb": 1024}


def parse_size(text):
    """Bytes in a size such as '3kb'."""
    number = text.rstrip("bk")
    return int(number) * UNITS[text[len(number):] or "b"]


def pair():
    return [1, 2]


class Box:
    """A box."""

    def __init__(self, width, height):
        self.width = width
        self.height = height

    def area(self):
        return self.width * self.height

    @property
    def size(self):
        return self._size

    @size.setter
    def size(self, value):
        self._size = value


def main(argv=None):
    if argv:
        print("usage: util", file=sys.stderr)
    return None
'''

UTIL_NEW = '''"""Small helpers."""
import sys

UNITS = {"b": 1, "kb": 1024}
SHARED = [1, 2]


def parse_size(text):
    """Bytes in a size such as '3kb'."""
    if text.endswith("kb"):
        raise ValueError(f"bad size: {text!r}")
    return int(text.rstrip("b"))


def pair():
    return SHARED


class Box:
    """A box."""

    def __init__(self, width, height):
        self.width = width
        self.height = height

    def area(self):
        print("area", self.width * self.height)
        return self.width * self.height

    @property
    def size(self):
        return self._size

    @size.setter
    def size(self, value):
        if value > 2:
            return
        self._size = value


def main(argv=None):
    if argv:
        print("usage: util", file=sys.stderr)
        sys.exit(2)
    return None
'''

CORE_OLD = '''"""Core."""
from pkg.util import parse_size


def helper(x):
    return parse_size(x)
'''

CORE_NEW = '''"""Core."""
from pkg.util import parse_size
import pkg.missing_thing


def helper(x):
    return parse_size(x)
'''


def big(limit):
    """A module of more than 300 lines: functions of eight lines, and a module-level constant read by big_7."""
    out = ['"""Many functions."""', f"LIMIT = {limit}", ""]
    for n in range(45):
        out += ["", f"def big_{n}(x):", f'    """Function {n}."""', "    total = 0", "    for i in range(x):",
                "        total += i", "    if total > LIMIT:", "        return LIMIT", "    return total"]
    return "\n".join(out) + "\n"


def counterexample(call, old, new, **extra):
    return dict({"call": call, "old": old, "new": new, "class": "value", "phase": "sweep", "stable": True,
                 "difference": "the engine's own words", "input_notes": ["an engine note"], "provenance": "sweep"}, **extra)


def function(path, qualname, old, new, call, tier="A", status="counterexample", change="modified", **extra):
    return {"path": path, "qualname": qualname, "new_qualname": qualname, "change": change, "status": status, "tier": tier,
            "caveats": ["needs a stand-in for a dependency"],
            "counterexample": counterexample(call, old, new, **extra) if status == "counterexample" else None}


RETURN = lambda value, **more: dict({"kind": "return", "value": value}, **more)   # noqa: E731
PROBE_CLASS = "value: after result.append(<probe>), the result differs (the new version shares an object the old one did not)"
BODY = """<!-- Quill tips: hidden from readers -->
## Summary
Quill Code refactored `parse_size`; QuillCode kept the API. Uses cursor pagination in the Cursor rules.
No behaviour change intended. Thanks @dana and @quill[bot].
See https://quill.example/sessions/abc for the session.

🤖 Generated with [Quill Code](https://quill.example/code)

Co-Authored-By: Quill <noreply@quill.example>
"""


@pytest.fixture
def world(tmp_path):
    origin = tmp_path / "origins" / "acme" / "widgets"
    origin.mkdir(parents=True)
    repo = str(origin)
    git(repo, "init", "-q")
    write(repo, {"pkg/__init__.py": "", "pkg/util.py": UTIL_OLD, "pkg/core.py": CORE_OLD, "pkg/big.py": big(10)})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    write(repo, {"pkg/util.py": UTIL_NEW, "pkg/core.py": CORE_NEW, "pkg/big.py": big(5)})
    git(repo, "commit", "-q", "-am", "head")
    head = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/pull/7/head", head)
    functions = [
        function("pkg/util.py", "parse_size", RETURN("1024"),
                 {"kind": "raise", "error": "ValueError", "message": "bad size: '1kb'", "raised_by": "raise statement"},
                 "parse_size('1kb')"),
        function("pkg/util.py", "Box.area", RETURN("6"), RETURN("6", printed="area 6\n", stderr="a note\n"),
                 "Box(2, 3).area()", tier="B", **{"class": "printed output"}),
        function("pkg/util.py", "Box.size.setter", RETURN("None", state="self._size = 3"),
                 RETURN("None", state="self._size = <absent>"), "obj = Box(1, 1)\nobj.size = 3",
                 **{"class": "mutation: the state differs"}),
        function("pkg/util.py", "main", RETURN("None", stderr="usage: util\n"),
                 {"kind": "raise", "error": "SystemExit", "message": "2", "exit_code": "2", "stderr": "usage: util\n"},
                 "main(argv=['x'])"),
        function("pkg/util.py", "pair", RETURN("[1, 2]", after_probe="[1, 2, <probe>]"),
                 RETURN("[1, 2]", after_probe="[1, 2, <probe>, <probe>]"), "pair()  # the second call differs",
                 **{"class": PROBE_CLASS}),
        function("pkg/core.py", "helper", RETURN("the module loads"),
                 {"kind": "raise", "error": "ModuleNotFoundError", "message": "No module named 'pkg.missing_thing'", "line": 3},
                 "import pkg.core  # the module of helper", load=True, phase="loading",
                 **{"class": "the new version fails when its module is loaded (line 3: ModuleNotFoundError)"}),
        function("pkg/big.py", "big_7", RETURN("x" * 397 + "..."), {"kind": "timeout"}, "big_7(10 ** 9)",
                 change="affected", via=["LIMIT"]),
        function("pkg/util.py", "Box.__init__", None, None, None, status="no_difference"),
    ]
    records = [
        {"id": 101, "repo": "acme/widgets", "number": 7, "base": base, "head": head, "title": "Refactor size helpers",
         "agent": "Quill_Code", "merged": True, "claim": "refactor", "tier": "A", "functions": functions},
        {"id": 102, "repo": "acme/gone", "number": 3, "base": "1" * 40, "head": "2" * 40, "title": "perf: faster parse",
         "agent": "Pilotfish", "merged": False, "claim": "perf", "tier": "B",
         "functions": [function("fast.py", "parse", RETURN("1"), RETURN("2"), "parse('1')")]},
        {"id": 103, "repo": "acme/widgets", "number": 8, "base": base, "head": head, "title": "unchanged", "agent": "Cursor",
         "merged": True, "claim": "refactor", "tier": "A", "functions": []},
    ]
    with open(tmp_path / "records.jsonl", "w", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(r) + "\n" for r in records))
    frame = [
        {"id": 101, "title": "Refactor size helpers (Quill)", "body": BODY, "agent": "Quill_Code", "user": "quill[bot]"},
        {"id": 102, "title": "perf: faster parse",
         "body": "Speeds up parsing.\n\nLink to Pilotfish run: https://app.pilotfish.example/sessions/42\nRequested by: @dana\n",
         "agent": "Pilotfish", "user": "pilotfish-integration[bot]"},
        {"id": 103, "title": "unchanged", "body": "", "agent": "Cursor", "user": "dana"},
    ]
    with open(tmp_path / "frame.jsonl", "w", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(r) + "\n" for r in frame))
    return {"tmp": tmp_path, "records": str(tmp_path / "records.jsonl"), "frame": str(tmp_path / "frame.jsonl"),
            "remote": str(tmp_path / "origins") + "/{repo}", "base": base, "head": head}


def make(world, out="packets", seed=adj.SEED, frame=True):
    out_dir = str(world["tmp"] / out)
    work = str(world["tmp"] / "work")
    key = adj.make_packets(world["records"], out_dir, frame=world["frame"] if frame else None, work=work, seed=seed,
                           remote=world["remote"], log=lambda *a: None)
    texts = {}
    for pid in key["packets"]:
        with open(os.path.join(out_dir, f"{pid}.md"), encoding="utf-8") as handle:
            texts[pid] = handle.read()
    return key, texts, out_dir


def by_name(key, texts, qualname):
    [pid] = [p for p, e in key["packets"].items() if e["qualname"] == qualname]
    return pid, texts[pid]


def test_one_packet_per_counterexample_with_a_private_key(world):
    key, texts, out_dir = make(world)
    entries = key["packets"]
    assert len(entries) == 8   # seven counterexamples in one record, one in another; no packet for no_difference
    assert sorted(os.listdir(out_dir)) == sorted([f"{pid}.md" for pid in entries] + ["key.json"])
    pid, _ = by_name(key, texts, "parse_size")
    assert entries[pid] == {
        "record": 101, "repo": "acme/widgets", "number": 7, "path": "pkg/util.py", "qualname": "parse_size",
        "new_qualname": "parse_size", "change": "modified", "tier": "A", "caveats": ["needs a stand-in for a dependency"],
        "claim": "refactor", "claim_tier": "A", "merged": True, "agent": "Quill_Code", "missing": [], "agent_named_in": [],
        "functions": [{"path": "pkg/util.py", "qualname": "parse_size", "new_qualname": "parse_size", "change": "modified",
                       "tier": "A", "caveats": ["needs a stand-in for a dependency"]}]}
    with open(os.path.join(out_dir, "key.json"), encoding="utf-8") as handle:
        assert json.load(handle)["packets"] == entries
    assert not os.listdir(world["tmp"] / "work")   # each clone is removed once its packets are written


def test_one_packet_per_distinct_counterexample_of_a_pull_request(world):
    """Functions of one pull request with the same call (the comment naming the function a module load was checked for
    left out) and the same outcomes are one counterexample: one packet, which names the others, and a key entry that
    lists every function it stands for, at the strongest of their tiers.  Another outcome, or another pull request,
    is another packet."""
    with open(world["records"], encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle]
    record = records[0]
    loads = [f for f in record["functions"] if (f.get("counterexample") or {}).get("load")]
    assert len(loads) == 1
    load = loads[0]
    twin = json.loads(json.dumps(load))
    twin.update(qualname="helper_two", new_qualname="helper_two", tier="A", caveats=[])
    twin["counterexample"]["call"] = "import pkg.core  # the module of helper_two"
    other = json.loads(json.dumps(load))
    other.update(qualname="helper_three", new_qualname="helper_three")
    other["counterexample"]["call"] = "import pkg.core  # the module of helper_three"
    other["counterexample"]["new"]["message"] = "No module named 'pkg.other_thing'"
    same_call = json.loads(json.dumps(record["functions"][0]))     # parse_size's call and outcomes in another file
    same_call.update(path="pkg/core.py", tier="B")
    record["functions"] += [twin, other, same_call]
    with open(world["records"], "w", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(r) + "\n" for r in records))
    assert adj.distinct_key(load) == adj.distinct_key(twin) != adj.distinct_key(other)
    key, texts, _ = make(world)
    assert len(key["packets"]) == 9          # eight as before, and helper_three's other outcome
    pid, text = by_name(key, texts, "helper")
    entry = key["packets"][pid]
    assert [(f["qualname"], f["tier"]) for f in entry["functions"]] == [("helper", "A"), ("helper_two", "A")]
    assert entry["tier"] == "A"
    assert "The same input gave the same outcomes for these functions too: `helper_two` in `pkg/core.py`." in text
    assert "helper_three" not in text
    pid, text = by_name(key, texts, "parse_size")
    assert [(f["path"], f["tier"]) for f in key["packets"][pid]["functions"]] == [("pkg/util.py", "A"), ("pkg/core.py", "B")]
    assert key["packets"][pid]["tier"] == "A"
    assert "these functions too, whose code is not shown: `parse_size` in `pkg/core.py`." in text
    for pid, text in texts.items():
        assert "tier" not in text.lower() and "caveat" not in text.lower()
    weaker = json.loads(json.dumps(load))
    weaker.update(qualname="helper_four", tier="B")
    assert adj.key_entry(record, weaker, [], (), [weaker, dict(weaker, tier="B")])["tier"] == "B"


def test_ids_are_stable_ordered_and_keyed_by_path_and_name(world):
    key, texts, _ = make(world)
    again, texts_again, _ = make(world, out="again")
    assert list(key["packets"]) == sorted(key["packets"]) == list(again["packets"])
    assert texts == texts_again
    for pid, entry in key["packets"].items():
        assert pid == adj.packet_id(adj.SEED, entry["record"], entry["path"], entry["qualname"])
        assert len(pid) == 8 and int(pid, 16) >= 0
    other, _, _ = make(world, out="other", seed=7)
    assert not set(other["packets"]) & set(key["packets"])
    # two functions of one name in two files of one pull request get two ids
    assert adj.packet_id(1, 5, "a/train.py", "main") != adj.packet_id(1, 5, "b/train.py", "main")
    assert adj.packet_id(1, 5, "a.py", "f") == hashlib.sha256(b"1\n5\na.py::f").hexdigest()[:8]


def test_packets_name_no_agent_and_hold_no_engine_notes(world):
    key, texts, _ = make(world)
    for pid, text in texts.items():
        lowered = text.lower()
        for word in ("quill", "pilotfish", "co-authored", "generated with", "tips: hidden", "sessions/", "requested by"):
            assert word not in lowered, (pid, word)
        for word in ("tier", "caveat", "stand-in", "sweep", "the engine's own words", "an engine note", "phase",
                     "mutation: the state differs", "printed output", "shares an object", "strength"):
            assert word not in lowered, (pid, word)
        assert "## The pull request" in text and "## The code" in text and "## The input" in text
    pid, text = by_name(key, texts, "parse_size")
    assert "**Title:** Refactor size helpers ([agent])" in text
    assert "[agent] refactored `parse_size`; [agent] kept the API. Uses cursor pagination in the [agent] rules." in text
    assert "Thanks @dana and [bot]." in text
    assert "See [link removed] for the session." in text
    _, text = by_name(key, texts, "parse")
    assert "Speeds up parsing." in text and "@dana" not in text


def test_names_removes_names_logins_signatures_and_agent_links():
    names = adj.Names(["Quill_Code", "Pilotfish", "Cursor"], ["quill[bot]", "pilotfish-integration[bot]", "dana", "build-bot"])
    assert names.title("[Quill] Pilotfish: tidy (quill-code)") == "[[agent]] [agent]: tidy ([agent])"
    text = names.description(
        "Fix the cursor leak; see the Cursor docs. Opened on branch cursor/fix-1 and quill/fix-2.\n"
        "Pinged @build-bot and dana.\n"
        "Docs: https://example.com/page?cursor=2 and https://cursor.com/agents?id=3\n"
        "[![badge](https://img.shields.io/x)](https://example.com/plugin) Generated with [tool](https://quill.example/code)\n"
        "_Created by Quill Code for handoff._\n"
        '<a href="https://cursor.com/background-agent?bcId=1"><picture><img alt="Open" src="https://cursor.com/open.svg"></picture></a>\n'
        "Link to Pilotfish run: https://app.pilotfish.example/sessions/9\n"
        "co-authored-by: Someone <someone@example.com>\n"
        "<!-- unclosed comment: Quill was here\n"
        "and so on")
    assert text == ("Fix the cursor leak; see the [agent] docs. Opened on branch [agent]/fix-1 and [agent]/fix-2.\n"
                    "Pinged [bot] and dana.\n"
                    "Docs: https://example.com/page?cursor=2 and [link removed]")
    # a footer under the last rule that only names the agent goes with the rule; a rule between two parts stays
    text = names.description("Part one.\n\n---\n\nPart two.\n\n---\n\nShare your feedback on Pilotfish in our [survey](https://survey.example/x).\n")
    assert text == "Part one.\n\n---\n\nPart two."
    assert names.description("Quill") == "[agent]"


def test_code_old_and_new_in_full_methods_under_their_class(world):
    key, texts, _ = make(world)
    _, text = by_name(key, texts, "parse_size")
    assert 'def parse_size(text):\n    """Bytes in a size such as \'3kb\'."""\n    number = text.rstrip("bk")' in text
    assert 'raise ValueError(f"bad size: {text!r}")\n    return int(text.rstrip("b"))' in text
    assert "### Old version (before the pull request)" in text and "### New version (after the pull request)" in text
    _, text = by_name(key, texts, "Box.area")
    assert "class Box:\n    # [other members of the class are not shown]\n    def area(self):\n        return self.width" in text
    _, text = by_name(key, texts, "Box.size.setter")
    assert "    @size.setter\n    def size(self, value):\n        if value > 2:" in text
    pid, text = by_name(key, texts, "big_7")   # affected: its own code did not change, the module's constant did
    assert "The function's own code did not change" in text
    assert "    2 | LIMIT = 10" in text and "    2 | LIMIT = 5" in text
    assert "the body of this function is not shown" in text
    assert "The module-level statements of the module (408 lines), function bodies left out, numbered:" in text


def test_each_outcome_kind_reads_in_plain_words(world):
    key, texts, _ = make(world)
    _, text = by_name(key, texts, "parse_size")
    assert "**Returned:** `1024`" in text
    assert "**Raised** `ValueError` with the message: `bad size: '1kb'`" in text
    assert text.count("Printed nothing on standard output.") == 2 and text.count("Printed nothing on standard error.") == 2
    assert "parse_size('1kb')" in text
    _, text = by_name(key, texts, "Box.area")
    assert "**Printed on standard output:**\n\n```text\narea 6\n```" in text
    assert "**Printed on standard error:**\n\n```text\na note\n```" in text
    _, text = by_name(key, texts, "Box.size.setter")
    assert "**Afterwards:** `self._size = 3`" in text and "**Afterwards:** `self._size = <absent>`" in text
    assert "`<absent>` means that the name or item does not exist after the call." in text
    assert "obj = Box(1, 1)\nobj.size = 3" in text
    _, text = by_name(key, texts, "main")
    assert "**Exited:** it raised `SystemExit` with the code `2`; exit status 2." in text
    assert "It did not exit (no `SystemExit`)." in text
    assert text.count("usage: util") >= 2
    _, text = by_name(key, texts, "pair")
    assert "**After the caller then runs `result.append(<probe>)`:** `[1, 2, <probe>]`" in text
    assert "`<probe>` stands for a new object made for the check" in text
    assert "The outcomes below are those of the last call." in text
    pid, text = by_name(key, texts, "big_7")
    assert "**Did not finish** within the time limit given to the call" in text
    assert "\n```\n\n*[cut for length in the record, which keeps only the first 397 characters]*" in text
    assert not any(line.startswith("```") and line.strip("`") for line in text.splitlines()
                   if not line.startswith(("```text", "```python", "````text", "````python")))
    assert key["packets"][pid]["missing"] == ["old outcome: value cut in the record"]


def test_module_load_failure_shows_the_modules(world):
    key, texts, _ = make(world)
    pid, text = by_name(key, texts, "helper")
    assert "a module fails to load in the new version" in text
    assert "The module loaded without an error." in text
    assert "Loading the module raised `ModuleNotFoundError` at line 3 of `pkg/core.py`, with the message: " \
           "`No module named 'pkg.missing_thing'`" in text
    assert "### `pkg/core.py`, old version (before the pull request)" in text
    assert "The whole module (6 lines), numbered:" in text and "The whole module (7 lines), numbered:" in text
    assert "    3 | import pkg.missing_thing" in text and "    5 | def helper(x):" in text
    assert "import pkg.core  # the module of helper" in text
    assert key["packets"][pid]["missing"] == []


def test_module_listing_and_lookup():
    listing, how = adj.module_listing(big(3))
    assert how.startswith("the module-level statements of the module (") and "function bodies left out" in how
    assert "    5 | def big_0(x):" in listing and "|     # [lines 6-12: the body of this function is not shown]" in listing
    assert "total += i" not in listing
    from tq.claimcheck.slicer import DictTree
    files = DictTree({"a/settings.py": "", "b/c/settings.py": "", "b/c/app.py": "", "pkg/sub/__init__.py": ""})
    assert adj.module_file(files, "settings", "b/c/app.py") == "b/c/settings.py"
    assert adj.module_file(files, "pkg.sub", "x.py") == "pkg/sub/__init__.py"
    assert adj.module_file(files, "nothing", "x.py") is None


def test_a_failing_line_keeps_the_bodies_it_uses():
    source = ('"""Keys."""\n\n\ndef _load():\n    """Read the keys."""\n    raise Exception("no keys")\n\n\n'
              'class Store:\n    def __init__(self):\n        self.items = {}\n\n    def get(self, key):\n        return self.items[key]\n\n\n'
              'KEYS = _load()\nSTORE = Store()\n') + big(3)
    assert adj.used_at(source, 17) == {"_load"}
    assert adj.used_at(source, 18) == {"Store.__new__", "Store.__init__", "Store.__post_init__"}
    assert adj.used_at(source, 0) == set() and adj.used_at("def (", 1) == set()
    listing, how = adj.module_listing(source, adj.used_at(source, 17), 17)
    assert '    6 |     raise Exception("no keys")' in listing and "self.items = {}" not in listing
    assert "total += i" not in listing
    assert how.endswith("except those of `_load`, which the failing line uses")
    listing, how = adj.module_listing(source, adj.used_at(source, 18))
    assert "   11 |         self.items = {}" in listing and "return self.items[key]" not in listing
    listing, _ = adj.module_listing(source, (), 6)   # a line inside a function keeps that function whole
    assert '    6 |     raise Exception("no keys")' in listing


def test_a_pull_request_that_cannot_be_fetched_still_gets_a_packet(world):
    key, texts, _ = make(world)
    pid, text = by_name(key, texts, "parse")
    assert "*The code could not be fetched.*" in text and "origins" not in text
    assert key["packets"][pid]["missing"][0].startswith("code (could not be fetched")
    assert "**Returned:** `1`" in text and "**Returned:** `2`" in text


def test_without_a_frame_the_packet_says_there_is_no_description(world):
    key, texts, _ = make(world, frame=False)
    pid, text = by_name(key, texts, "parse_size")
    assert "*No description is available for this pull request.*" in text
    assert "**Title:** Refactor size helpers" in text
    assert key["packets"][pid]["missing"] == ["description (no frame given)"]


def test_a_parquet_frame_needs_pyarrow_or_pandas(tmp_path, monkeypatch):
    for name in ("pyarrow", "pyarrow.parquet", "pandas"):
        monkeypatch.setitem(sys.modules, name, None)
    with pytest.raises(adj.InputError, match="pyarrow or pandas"):
        adj.read_frame(str(tmp_path / "frame.parquet"), [1])


def test_the_command_line_writes_packets(world, capsys):
    out_dir = str(world["tmp"] / "cli")
    status = adj.main(["packets", world["records"], out_dir, "--frame", world["frame"], "--work",
                       str(world["tmp"] / "work"), "--remote", world["remote"]])
    assert status == 0
    printed = capsys.readouterr().out
    assert printed.startswith("8 packets in ") and "(tier A 7, tier B 1)" in printed
    assert "could not include: code (could not be fetched" in printed


# --- the tally -----------------------------------------------------------------------------------------------------------

KEY = {"seed": 1, "packets": {
    "a1": {"tier": "A", "claim": "refactor", "merged": True},
    "a2": {"tier": "A", "claim": "refactor", "merged": False},
    "a3": {"tier": "A", "claim": "perf", "merged": True},
    "a4": {"tier": "A", "claim": "perf", "merged": False},
    "b1": {"tier": "B", "claim": "refactor", "merged": True},
    "b2": {"tier": "B", "claim": "both", "merged": False},
}}


def answer(packet, reviewer, fits, stated):
    return {"packet": packet, "reviewer": reviewer, "fits": fits, "stated": stated, "fits_reason": "r", "stated_reason": "r"}


FIRST = [answer("a1", "r1", "yes", "no"), answer("a1", "r2", "yes", "no"),            # both confirm
         answer("a2", "r1", "no", "no"), answer("a2", "r2", "borderline", "no"),       # neither: borderline does not fit
         answer("a3", "r1", "yes", "no"), answer("a3", "r2", "yes", "yes"),           # they differ; the third decides
         answer("a4", "r1", "yes", "no"), answer("a4", "r2", "borderline", "no"),     # they differ; no third yet
         answer("b1", "r1", "yes", "no")]                                            # one answer only; b2 has none
THIRD = [answer("a3", "r3", "yes", "no"), answer("a1", "r3", "no", "no")]


def files(tmp_path, first=FIRST, third=THIRD, key=KEY):
    paths = {}
    for name, rows in (("key.json", None), ("answers.jsonl", first), ("third.jsonl", third)):
        path = tmp_path / name
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(key) if rows is None else "".join(json.dumps(r) + "\n" for r in rows))
        paths[name] = str(path)
    return paths


def test_tally_decides_counts_and_reports_what_is_open(tmp_path):
    result = adj.tally(KEY, FIRST, THIRD)
    assert result["confirmed"]["A"] == {"count": 2, "of": 4, "share": 0.5}
    assert result["confirmed"]["B"] == {"count": 0, "of": 2, "share": 0.0}
    assert result["confirmed"]["all"]["count"] == 2
    assert result["kc2"] == {"tier_A_share": 0.5, "line": 0.7, "result": "below the line", "final": False,
                             "tier_A_not_decided": 1}
    assert result["by_claim_type"]["refactor"]["A"] == {"count": 1, "of": 2, "share": 0.5}
    assert result["by_claim_type"]["perf"]["A"] == {"count": 1, "of": 2, "share": 0.5}
    assert result["by_claim_type"]["both"]["B"] == {"count": 0, "of": 1, "share": 0.0}
    assert result["by_merged"]["merged"]["A"] == {"count": 2, "of": 2, "share": 1.0}
    assert result["by_merged"]["not merged"]["A"] == {"count": 0, "of": 2, "share": 0.0}
    assert result["not_decided"] == {"count": 3, "needs_third": ["a4"], "fewer_than_two_answers": {"b1": 1, "b2": 0}}
    assert result["third_answers_ignored"] == ["a1"]


def test_tally_agreement_and_kappa():
    agreement = adj.tally(KEY, FIRST, THIRD)["agreement"]
    assert agreement["pairs"] == 4
    # fits: (yes, yes) (no, borderline) (yes, yes) (yes, borderline); chance (3*2 + 1*0) / 16
    assert agreement["fits"]["raw"] == 0.5 and agreement["fits"]["kappa"] == pytest.approx(0.2)
    # stated: three of four "no, no" and one "no, yes"; chance 12 / 16, so no agreement beyond chance
    assert agreement["stated"]["raw"] == 0.75 and agreement["stated"]["kappa"] == pytest.approx(0.0)
    assert agreement["confirmed"]["raw"] == 0.5 and agreement["confirmed"]["kappa"] == pytest.approx(0.2)
    assert adj.kappa([("yes", "yes"), ("yes", "yes")], adj.FITS) == (1.0, None)
    assert adj.kappa([], adj.FITS) == (None, None)


def test_person_check_subset_is_stable_and_written_next_to_the_answers(tmp_path, capsys):
    paths = files(tmp_path)
    result = adj.run_tally(paths["key.json"], paths["answers.jsonl"], paths["third.jsonl"])
    expected = sorted(KEY["packets"], key=lambda p: hashlib.sha256(f"{adj.PERSON_SEED}{p}".encode()).hexdigest())[:2]
    assert result["person_check"]["packets"] == expected   # ceil(20% of 6) = 2
    with open(tmp_path / "person_check.txt", encoding="utf-8") as handle:
        assert handle.read().split() == expected
    other = adj.tally(KEY, FIRST[:2], [])
    assert other["person_check"]["packets"] == expected   # the answers do not move it
    assert adj.person_check([f"p{n}" for n in range(11)]) == adj.person_check([f"p{n}" for n in reversed(range(11))])
    assert len(adj.person_check([f"p{n}" for n in range(11)])) == 3
    text = capsys.readouterr().out
    assert "tier A     2 / 4    50.0%" in text
    assert "KC2 compares the tier-A share with 70%: 50.0%, below the line (not final: 1 tier-A packets" in text
    assert "still needing a third answer (the first two confirmations differ): a4" in text
    assert "with fewer than two answers: b1 (1 answer), b2 (0 answers)" in text
    assert "Not decided, so counted as not confirmed: 3" in text
    assert "fits      raw 50.0% (2/4)   Cohen's kappa 0.20" in text


def test_tally_json_and_the_line(tmp_path, capsys):
    first = [answer(p, r, "yes", "no") for p in ("a1", "a2", "a3") for r in ("r1", "r2")] + \
            [answer("a4", "r1", "no", "no"), answer("a4", "r2", "no", "no")] + \
            [answer(p, r, "yes", "no") for p in ("b1", "b2") for r in ("r1", "r2")]
    paths = files(tmp_path, first=first, third=[])
    assert adj.main(["tally", paths["key.json"], paths["answers.jsonl"], "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["confirmed"]["A"]["count"] == 3 and result["kc2"]["result"] == "at or above the line"
    assert result["kc2"]["final"] is True and result["not_decided"]["count"] == 0
    assert result["agreement"]["fits"]["kappa"] == pytest.approx(1.0)


def test_why_packets_are_not_confirmed():
    key = {"seed": 1, "packets": {pid: {"tier": "A", "claim": "refactor", "merged": True} for pid in
                                  ("p1", "p2", "p3", "p4", "p5", "p6")}}
    first = [answer("p1", "r1", "yes", "yes"), answer("p1", "r2", "yes", "yes"),               # stated
             answer("p2", "r1", "no", "no"), answer("p2", "r2", "borderline", "no"),           # input does not fit
             answer("p3", "r1", "borderline", "yes"), answer("p3", "r2", "no", "yes"),         # both
             answer("p4", "r1", "yes", "yes"), answer("p4", "r2", "no", "no"),                 # mixed
             answer("p5", "r1", "yes", "no"), answer("p5", "r2", "yes", "yes"),                # the third decides: stated
             answer("p6", "r1", "yes", "no"), answer("p6", "r2", "yes", "no")]                 # confirmed: not counted
    result = adj.tally(key, first, [answer("p5", "r3", "yes", "yes")])
    assert result["not_confirmed_why"]["A"] == {"stated": 2, "input does not fit": 1, "both": 1, "mixed": 1}
    assert result["not_confirmed_why"]["B"] == {"stated": 0, "input does not fit": 0, "both": 0, "mixed": 0}
    assert result["confirmed"]["A"]["count"] == 1
    assert adj.counts(result)["not_confirmed_why"] == result["not_confirmed_why"]
    # packets not decided are not counted: KEY's a4 waits for a third, b1 and b2 lack answers
    assert adj.tally(KEY, FIRST, THIRD)["not_confirmed_why"]["A"] == {"stated": 0, "input does not fit": 1, "both": 0,
                                                                      "mixed": 0}
    text = adj.tally_text(result, "person_check.txt")
    assert "tier A  stated 2   input does not fit 1   both 1   mixed 1" in text


@pytest.mark.parametrize("count,total,expected", [
    (7, 18, [0.173, 0.6425]), (0, 10, [0.0, 0.3085]), (10, 10, [0.6915, 1.0]), (1, 1, [0.025, 1.0]),
    (3, 50, [0.0125, 0.1655]), (25, 60, [0.2907, 0.5512]), (119, 200, [0.5235, 0.6637]), (0, 0, None),
])
def test_clopper_pearson_interval(count, total, expected):
    # the expected ends are scipy's beta quantiles, rounded the same way
    assert adj.clopper_pearson(count, total) == expected


def test_counts_name_no_packet_and_carry_intervals(tmp_path, capsys):
    paths = files(tmp_path)
    about = "two automated reviewers per packet, a third where their confirmations differ"
    assert adj.main(["tally", paths["key.json"], paths["answers.jsonl"], "--third", paths["third.jsonl"], "--counts",
                     "--about", about]) == 0
    text = capsys.readouterr().out
    result = json.loads(text)
    assert result["about"] == about and result["packets"] == 6 and result["kc2"]["tier_A_not_decided"] == 1
    assert result["confirmed"]["A"] == {"count": 2, "of": 4, "share": 0.5, "interval_95": [0.0676, 0.9324]}
    assert result["by_merged"]["merged"]["A"]["interval_95"] == [0.1581, 1.0]
    assert result["not_decided"] == {"count": 3, "needs_third": 1, "fewer_than_two_answers": 2}
    assert result["third_answers_ignored"] == 1 and result["person_check"]["packets"] == 2
    for pid in KEY["packets"]:
        assert f'"{pid}"' not in text


def test_about_needs_counts(tmp_path, capsys):
    paths = files(tmp_path)
    with pytest.raises(SystemExit):
        adj.main(["tally", paths["key.json"], paths["answers.jsonl"], "--about", "x"])
    assert "--about goes with --counts" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        adj.main(["tally", paths["key.json"], paths["answers.jsonl"], "--json", "--counts"])


@pytest.mark.parametrize("first,third,message", [
    ([answer("a1", "r1", "yes", "no"), answer("a1", "r1", "no", "no")], [], "answered packet a1 twice"),
    ([answer("a1", "r1", "yes", "no"), answer("a1", "r2", "no", "no"), answer("a1", "r3", "no", "no")], [], "more than two"),
    ([answer("zz", "r1", "yes", "no")], [], "no packet 'zz'"),
    ([answer("a1", "r1", "maybe", "no")], [], "fits must be one of"),
    ([answer("a1", "r1", "yes", "partly")], [], "stated must be one of"),
    ([answer("a1", "r1", "yes", "no"), answer("a1", "r2", "no", "no")], [answer("a1", "r2", "yes", "no")], "one of the first two"),
])
def test_tally_refuses_answers_it_cannot_count(tmp_path, capsys, first, third, message):
    paths = files(tmp_path, first=first, third=third)
    assert adj.main(["tally", paths["key.json"], paths["answers.jsonl"], "--third", paths["third.jsonl"]]) == 2
    assert message in capsys.readouterr().err
