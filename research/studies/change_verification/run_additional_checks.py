"""Additional CLI and randomized checks on an owned verify-change demo fixture.

First run run_demo.py with a new --output directory, then pass that same
--output here. The tuple fixture must not already exist. Historical results
for cf7e1c4 are saved under results/retest-cf7e1c4; absolute paths in those
records describe the original run (its checkout folder is shown as <checkout>)
and are not portable freshness checks.
"""
import argparse
from pathlib import Path
import importlib.util
import json
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", required=True, type=Path, help="Output of a fresh run_demo.py invocation")
parser.add_argument("--lean", type=Path, default=ROOT / ".venv/bin/lean")
options = parser.parse_args()
OUT = options.output.resolve()
if (OUT / "tuple-repository").exists():
    parser.error("Choose a fresh demo output; existing tuple repositories are preserved")
REPO = OUT / "fixture-repository"
LEAN = options.lean.resolve()
CERTIFICATE = OUT / "verified/certificate.json"
BASE = json.loads((OUT / "summary.json").read_text())["actual_git_base"]
checks = []

def run(name, args, expected):
    result = subprocess.run([sys.executable, "-m", "tq", "verify-change", *map(str, args)], cwd=ROOT, capture_output=True, text=True)
    checks.append({"name": name, "exit_code": result.returncode, "expected_exit_code": expected, "passed": result.returncode == expected, "stdout": result.stdout, "stderr": result.stderr})
    assert result.returncode == expected, (name, result.stdout, result.stderr)
    return result

run("fresh certificate", ["--check", CERTIFICATE, "--worktree", REPO], 0)
report = json.loads((OUT / "verified/report.json").read_text())
for row in report["functions"]:
    guard = OUT / "verified" / row["artifact_directory"] / "Guard.py"
    original = guard.read_bytes()
    try:
        guard.write_bytes(original + b"# altered after verification\n")
        run("tampered guard: " + row["function"], ["--check", CERTIFICATE, "--worktree", REPO], 2)
    finally:
        guard.write_bytes(original)
    module_spec = importlib.util.spec_from_file_location("guard_" + row["function"], guard)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    rng = random.Random(2184)
    accepted = rejected = 0
    for i in range(500):
        n = rng.randrange(30)
        posts = [{"score": rng.choice([-10**30, -1, 0, 1, 10**30]), "id": uid * 13 + 5} for uid in rng.sample(range(100), n)]
        if i % 3 == 0:
            posts.sort(key=lambda p: (-p["score"], p["id"]))
        k = rng.choice([0, 1, n // 2, n, n + 7, 10**30])
        reference = sorted(posts, key=lambda p: (-p["score"], p["id"]))[:k]
        saved = [p.copy() for p in posts]
        assert module.guarded(posts, k) == reference
        assert posts == saved
        if module.condition(posts, k):
            accepted += 1
            assert module._candidate(posts, k) == reference
        else:
            rejected += 1
    checks.append({"name": "random guard/fallback outputs: " + row["function"], "passed": True, "cases": 500, "guard_accepts": accepted, "guard_rejects": rejected})
    invalid = [((), 0), ([], -1), ([], True), ([{"score": True, "id": 0}], 1), ([{"score": 1, "id": 0}, {"score": 2, "id": 0}], 1), ([{"score": 1, "id": -1}], 1), ([{"score": 1, "id": 0, "extra": 1}], 1)]
    for posts, k in invalid:
        assert module.condition(posts, k) is False
        try:
            module.guarded(posts, k)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid input accepted")
    checks.append({"name": "invalid domain: " + row["function"], "passed": True, "cases": len(invalid)})

unrelated = REPO / "notes.txt"
try:
    unrelated.write_text("unrelated observed input\n")
    run("unrelated input stales certificate", ["--check", CERTIFICATE, "--worktree", REPO], 2)
finally:
    unrelated.unlink()
run("restored inputs and artifacts are fresh", ["--check", CERTIFICATE, "--worktree", REPO], 0)

source = REPO / "feed/posts.py"
original = source.read_bytes()
head = "from .ranking import rank_key\n"
cases = {
    "side-effect": head + "def top_posts(posts,k):\n    posts.clear()\n    return posts[:k]\n",
    "loop": head + "def top_posts(posts,k):\n    for post in posts:\n        pass\n    return posts[:k]\n",
    "reverse-order": head + "def top_posts(posts,k):\n    return sorted(posts,key=lambda p:(p['score'],p['id']))[:k]\n",
    "wrong-slice": head + "def top_posts(posts,k):\n    return posts[:k+1]\n",
    "import-initialization": "open('SHOULD_NOT_EXIST','w').write('bad')\n" + head + "def top_posts(posts,k):\n    return posts[:k]\n",
}
try:
    for name, content in cases.items():
        source.write_text(content)
        destination = OUT / ("negative-" + name)
        run("unsupported source: " + name, ["--base", BASE, "--worktree", REPO, "--file", "feed/posts.py", "--function", "top_posts", "--output", destination, "--lean", LEAN, "--rounds", "1"], 2)
        result = json.loads((destination / "report.json").read_text())
        assert result["status"] == "unknown", result
        assert not result["all_selected_functions_have_model_proofs"]
        assert not (ROOT / "SHOULD_NOT_EXIST").exists()
finally:
    source.write_bytes(original)
run("fresh certificate after restoring source", ["--check", CERTIFICATE, "--worktree", REPO], 0)

# Verify an independent tuple fixture using both a renamed argument and aliases.
tuple_repo = OUT / "tuple-repository"
tuple_repo.mkdir()
(tuple_repo / "posts.py").write_text("def top_posts(items, count):\n    ordered = sorted(items, key=lambda item: (-item[0], item[1]))\n    return ordered[:count]\n")
for args in [["init", "-q"], ["add", "."], ["-c", "user.name=TQ test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Tuple baseline"]]:
    subprocess.run(["git", "-C", str(tuple_repo), *args], check=True, capture_output=True)
(tuple_repo / "posts.py").write_text("def top_posts(items, count):\n    prefix = items[:count]\n    return prefix\n")
run("tuple inputs with aliases and renamed parameters", ["--base", "HEAD", "--worktree", tuple_repo, "--file", "posts.py", "--output", OUT / "tuple-verified", "--lean", LEAN, "--rounds", "1"], 0)
result = json.loads((OUT / "tuple-verified/report.json").read_text())
assert result["functions"][0]["representation"] == "tuple"
assert result["functions"][0]["coverage"]["accepted"] == 60
(OUT / "additional-checks.json").write_text(json.dumps(checks, indent=2) + "\n")
print(json.dumps({"passed": len(checks), "checks": [{key: value for key, value in row.items() if key not in {"stdout", "stderr"}} for row in checks]}, indent=2))
