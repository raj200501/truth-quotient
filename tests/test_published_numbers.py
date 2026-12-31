"""The numbers the README and the Claim Check study quote are the ones in the committed result files.

Each test reads a result file, works out from it what the page should say, and looks for that text on the page that
quotes it. A re-run that changes a number then fails here until the pages say the new one; a hand edit to a result
file that its own rows do not support fails too. Percentages are the files' values to one decimal, rounded half up,
as the pages print them.
"""

import collections
import decimal
import importlib.util
import json
import math
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUDY = os.path.join(ROOT, "research", "studies", "claim_check")
RESULTS = os.path.join(STUDY, "results")


def load(name):
    with open(os.path.join(RESULTS, name), encoding="utf-8") as f:
        return json.load(f)


def page(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def section(text, heading):
    """The text under a level-2 heading, up to the next one."""
    start = text.index("\n## %s\n" % heading)
    end = text.find("\n## ", start + 1)
    return text[start:end if end != -1 else len(text)]


def pct(x, places=1):
    """A share in [0, 1] as the pages print it: a percentage, rounded half up."""
    q = decimal.Decimal(1).scaleb(-places)
    return str((decimal.Decimal(str(x)) * 100).quantize(q, rounding=decimal.ROUND_HALF_UP))


@pytest.fixture(scope="module")
def adjudicate():
    spec = importlib.util.spec_from_file_location("adjudicate", os.path.join(STUDY, "adjudicate.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FUNNEL_ROWS = [
    ("Drawn", "pull_requests"),
    ("Fetched", "fetched"),
    ("Has a changed function to check", "with_a_function_to_check"),
    ("At least one function compared", "checkable"),
    ("**Reaches a verdict (KC1)**", "reach_a_verdict"),
]


@pytest.mark.parametrize("summary, heading", [
    ("pilot_summary.json", "Pilot result"),
    ("pilot2_summary.json", "Second pilot"),
])
def test_each_pilots_funnel_and_kc1_are_its_files(summary, heading):
    s = load(summary)
    whole = page("research", "studies", "claim_check", "README.md")
    text = section(whole, heading)
    funnel, tiers, kc1 = s["funnel"], s["funnel_by_claim_tier"], s["kc1"]
    for label, key in FUNNEL_ROWS:
        cells = [funnel[key], tiers["A"][key], tiers["B"][key]]
        if label.startswith("**"):
            cells = ["**%s**" % c for c in cells]
        row = "| %s | %s |" % (label, " | ".join(map(str, cells)))
        assert row in text, row
        assert tiers["A"][key] + tiers["B"][key] == funnel[key], key
    assert (kc1["count"], kc1["of"]) == (funnel["reach_a_verdict"], funnel["pull_requests"])
    needed = math.ceil(round(kc1["threshold"] * kc1["of"], 9))
    assert kc1["count"] < needed and kc1["result"].startswith("fires")
    assert "needed %d" % needed in whole


def test_the_readme_quotes_both_pilots_and_the_review():
    first, second = load("pilot_summary.json")["kc1"], load("pilot2_summary.json")["kc1"]
    a = load("pilot2_adjudication.json")["confirmed"]["A"]
    readme = page("README.md")
    assert "%d and then %d (%s%%) reached a verdict" % (first["count"], second["count"], pct(second["share"])) in readme
    assert "%d of the second pilot's %d top-grade counterexamples" % (a["count"], a["of"]) in readme
    low, high = a["interval_95"]
    assert "95%% CI %s–%s%%" % (pct(low, 0), pct(high, 0)) in readme


def test_the_adjudication_counts_are_their_own_intervals(adjudicate):
    adj = load("pilot2_adjudication.json")
    text = section(page("research", "studies", "claim_check", "README.md"), "Second pilot")
    for key, label in (("A", "A"), ("B", "B"), ("all", "All")):
        c = adj["confirmed"][key]
        assert c["share"] == round(c["count"] / c["of"], 4)
        assert list(adjudicate.clopper_pearson(c["count"], c["of"])) == c["interval_95"]
        low, high = c["interval_95"]
        row = "| %s | %d | %d (%s%%) | %s%%–%s%% |" % (
            label, c["of"], c["count"], pct(c["share"]), pct(low), pct(high))
        assert row in text, row
    a, b = adj["confirmed"]["A"], adj["confirmed"]["B"]
    both = adj["confirmed"]["all"]
    assert (a["count"] + b["count"], a["of"] + b["of"]) == (both["count"], both["of"])
    assert adj["packets"] == adj["confirmed"]["all"]["of"]


def test_the_adjudication_file_names_no_packet():
    """Only counts are published: no packet id, as a key or a value, anywhere in the file."""
    adj = load("pilot2_adjudication.json")
    seen = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                seen.append(k)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        else:
            seen.append(x)

    walk(adj)
    ids = [x for x in seen if isinstance(x, str) and re.fullmatch(r"[0-9a-f]{8,}", x)]
    assert ids == []
    assert isinstance(adj["person_check"]["packets"], int)


def test_the_standard_library_numbers_are_its_rows():
    v = load("stdlib_validation.json")
    mutants = [r for r in v["results"] if r["kind"] == "mutant" and not r["ablate"]]
    controls = [r for r in v["results"] if r["kind"] == "control"]
    caught = [r for r in mutants if r["status"] == "counterexample"]
    assert all(r["reproduced"] for r in caught)
    tier_a = sum(r["tier"] == "A" for r in caught)
    controls_by = collections.Counter(r["status"] for r in controls)
    probes_by = collections.Counter(p["status"] for p in v["probes"])
    assert controls_by["counterexample"] == 0 and probes_by["counterexample"] == 0
    readme, guide = page("README.md"), page("docs", "CLAIM_CHECK.md")
    assert "it caught %d of %d (%s%%), %d of them at tier A" % (
        len(caught), len(mutants), pct(len(caught) / len(mutants)), tier_a) in readme
    assert ("%d behavior-preserving rewrites (%d it could not check) or on %d functions compared with themselves "
            "(%d it could not check)" % (len(controls), controls_by["unknown"], len(v["probes"]), probes_by["unknown"])
            in readme)
    assert "reproduced counterexample for %d (%s%%), %d of them at tier A" % (
        len(caught), pct(len(caught) / len(mutants)), tier_a) in guide
    assert "%d behavior-preserving rewrites" % len(controls) in guide
    assert "on %d functions compared with themselves (%d no difference, %d unknown)" % (
        len(v["probes"]), probes_by["no_difference"], probes_by["unknown"]) in guide
    assert "`%s`" % v["engine_commit"][:7] in guide and not v["engine_dirty"]
