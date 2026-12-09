"""Exercise the ordinary verify-change CLI on real Git source revisions.

The demo creates an owned fixture repository, commits its reference functions,
edits its working files, and invokes the same command used for user worktrees.
No shortcut names or expected source IR are passed to the verifier.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from tq.verify_change import check_certificate

REFERENCE = """from .ranking import rank_key

def top_posts(posts, k):
    ranked = sorted(posts, key=rank_key)
    return ranked[:k]

def shortlist(posts, k):
    return sorted(posts, key=rank_key)[:k]
"""
CANDIDATE = """from .ranking import rank_key

def top_posts(posts, k):
    return posts[:k]

def shortlist(posts, k):
    return sorted(posts[:k], key=rank_key)
"""
RANKING = "def rank_key(post):\n    return (-post['score'], post['id'])\n"


def run(command,**kwargs):
    return subprocess.run(command,capture_output=True,text=True,**kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"data/cache/verify-change/demo")
    parser.add_argument("--lean",default=str(ROOT/".venv/bin/lean"))
    args = parser.parse_args()
    output = args.output.resolve()
    repo = output/"fixture-repository"
    if repo.exists():
        raise SystemExit("Choose an empty demo output directory; existing repositories are preserved")
    package = repo/"feed"
    package.mkdir(parents=True)
    (package/"__init__.py").write_text("")
    (package/"ranking.py").write_text(RANKING)
    (package/"posts.py").write_text(REFERENCE)
    for arguments in [["init","-q","-b","codex/verify-demo"],["add","."],
                      ["-c","user.name=TQ demo","-c","user.email=demo@example.invalid","commit","-qm","Reference functions"]]:
        result = run(["git","-C",str(repo),*arguments])
        if result.returncode:
            raise SystemExit(result.stderr)
    base = run(["git","-C",str(repo),"rev-parse","HEAD"],check=True).stdout.strip()
    (package/"posts.py").write_text(CANDIDATE)
    command = [sys.executable,"-m","tq","verify-change","--base",base,"--worktree",str(repo),
               "--output",str(output/"verified"),"--lean",args.lean]
    verified = run(command,cwd=ROOT)
    (output/"verify.log").write_text(verified.stdout+verified.stderr)
    if verified.returncode:
        raise SystemExit(verified.stdout+verified.stderr)
    certificate = output/"verified/certificate.json"
    fresh = check_certificate(certificate,repo)
    (package/"ranking.py").write_text(RANKING.replace("-post['score']","post['score']"))
    stale = check_certificate(certificate,repo)
    # Reanalyze the actual helper edit: the same entrypoint source now uses a
    # different order, and must no longer receive the earlier model proof.
    unknown_command = [*command]
    unknown_command[unknown_command.index("--output")+1] = str(output/"changed-helper")
    unknown = run(unknown_command,cwd=ROOT)
    (output/"changed-helper.log").write_text(unknown.stdout+unknown.stderr)
    (package/"ranking.py").write_text(RANKING)
    report = json.loads((output/"verified/report.json").read_text())
    helper_report = json.loads((output/"changed-helper/report.json").read_text())
    assert fresh["status"]=="current" and stale["status"]=="stale"
    assert unknown.returncode==2 and helper_report["status"] in {"partial","unknown"}
    assert any(row.get("function")=="shortlist" and row["status"]=="unknown" for row in helper_report["functions"])
    summary = {"actual_git_base":base,"verification":report["status"],
               "functions":[{"name":row["function"],"status":row["status"],"coverage":row["coverage"],
                             "unconditional_equivalence":row["unconditional_equivalence"]} for row in report["functions"]],
               "fresh_before_edit":fresh,"freshness_after_helper_edit":stale,
               "reanalyzed_changed_helper":helper_report["status"],
               "fixture_repository":str(repo),"report":str(output/"verified/report.json")}
    (output/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    main()
