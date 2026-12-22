"""Run the security-check loop on an owned fixture repository.

Scan the whole snapshot (a "new codebase"), find exploits by running the code,
check proofs and exploit theorems in Lean, apply the proved fixes to the
worktree, and rescan. Artifacts are copied to --output.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tq.security import analyze, render  # noqa: E402
from tq.verify_change import find_lean  # noqa: E402

HERE = Path(__file__).resolve().parent


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "data/cache/security-check/demo")
    parser.add_argument("--lean")
    args = parser.parse_args(argv)
    lean = find_lean(args.lean)
    if not lean:
        print("Lean 4.19.0 not found; pass --lean", file=sys.stderr)
        return 2
    repo = args.output / "repo"
    if repo.exists():
        print(f"{repo} exists; pass a new --output", file=sys.stderr)
        return 2
    shutil.copytree(HERE / "fixture", repo)
    git(repo, "init", "-q")
    git(repo, "add", ".")
    git(repo, "-c", "user.name=TQ fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
    before = analyze(repo, lean=lean, output=args.output / "1-scan", apply=True)
    after = analyze(repo, lean=lean, output=args.output / "2-rescan")
    summary = {"scan": before["summary"], "applied_fixes": before["applied_fixes"], "rescan": after["summary"],
               "lean": [before["lean"]["status"], after["lean"]["status"]]}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=1))
    print(render(before))
    print(render(after))
    print(json.dumps(summary, indent=1))
    return 0 if after["summary"]["vulnerable"] == 0 and before["lean"]["status"] == "checked" else 1


if __name__ == "__main__":
    raise SystemExit(main())
