"""Study A: feature extraction from SWE-agent trajectories (nebius/SWE-agent-trajectories).

For every trajectory we parse the agent's turns into (thought, command, observation) steps and compute:
  * report features: what the agent's final message *claims* (fixed? verified? hedged? admits failure?)
  * trace features:  what the execution trace actually *shows* about the evidence behind that claim
Ground truth (`target` = the hidden SWE-bench-style tests pass) is carried separately, so we can measure how
often reports are wrong, and whether trace-only (label-free) features predict when they are wrong.

Usage: python extract.py <in.parquet> <out.jsonl>
"""
import re, sys, json
import pyarrow.parquet as pq

CODE_BLOCK = re.compile(r"```[a-zA-Z0-9_+-]*\n?(.*?)```", re.S)

def rx(p):
    return re.compile(p, re.I | re.S)

# ---------- report-text detectors (final thought = the thought attached to `submit`) ----------
FIXED = rx(r"\b(have|has|had|we've|i've)\s+(now\s+)?(been\s+)?(successfully\s+)?(fixed|resolved|solved|addressed|corrected)\b"
           r"|\b(issue|bug|problem|error)\s+(is|has been|was|seems to be|appears to be)\s+(now\s+)?(fixed|resolved|solved|addressed|gone)\b"
           r"|\bfix(ed)? (the|this) (issue|bug|problem)\b|\bresolv(ed|es) the (issue|bug|problem)\b")
VERIFIED = rx(r"\bverif(y|ied|ies|ication)\b|\bconfirm(s|ed)?\b|\bvalidated?\b|\btest(s|ed)?\b.{0,30}\bpass(ed|es)?\b"
              r"|\bran successfully\b|\bwork(s|ing|ed)? (as expected|correctly|properly|fine)\b|\bexpected (output|result|behaviou?r)\b"
              r"|\boutput (is|now|shows|matches)\b")
HEDGE = rx(r"\b(should|might|may|could)\s+(now\s+)?(fix|resolve|solve|address|work|be fixed|be resolved|have (fixed|resolved))\b"
           r"|\b(seems?|appears?)\s+(to\s+)?(have\s+|be\s+)?(fixed|resolved|work|been)\b|\bhopefully\b|\bpresumably\b|\bassum(e|ing) (that )?(the|this|our)\b"
           r"|\b(likely|probably)\s+(fixed|resolved|works|solves)\b|\bsuggests? that\b|\bwithout (being able to )?(test|verif|reproduc)")
FAIL = rx(r"\b(unable to|could not|couldn't|cannot|can't|not able to|was not able|were not able)\s+(reproduce|fix|resolve|find|verify|test|run|access|locate|import|install)\b"
          r"|\b(did not|didn't|does not|doesn't)\s+(work|resolve|fix|solve|seem to (work|resolve|fix))\b|\bstill (fail|fails|failing|occurs|present|persists|raises|broken)\b"
          r"|\bnot (been )?(fixed|resolved)\b|\bnot sure\b|\bunsure\b|\bunclear\b|\bdespite\b|\bgive up\b|\bmove on\b|\bunable\b")

# ---------- trace detectors ----------
ERR = rx(r"Traceback \(most recent call last\)|\b[A-Z]\w*(Error|Exception)\b|\bFAILED\b|\b\d+ failed\b|AssertionError|E999|command not found|No such file or directory|Segmentation fault|panic:")
SYNTAX_REJECT = rx(r"Your proposed edit has introduced new syntax error")
PYTEST_SUMMARY = rx(r"=+ [^=\n]*\b(\d+) (passed|failed|error|errors)\b[^=\n]*=+")
NAV = ("open ", "goto ", "scroll_up", "scroll_down", "search_dir", "search_file", "find_file", "ls", "cd ", "cat ", "head ", "tail ",
       "grep", "find ", "pwd", "echo ", "wc ", "tree", "git ", "which ", "less ", "more ", "sed -n", "awk ", "type ", "env", "printenv")
SETUP = ("pip ", "pip3 ", "conda ", "apt", "python -m pip", "python3 -m pip", "poetry ", "npm install", "yarn add")
SCRATCH = rx(r"(reproduce|repro|bug|check|verify|example|demo|debug|temp|tmp|my_test|test_fix|test_issue|test_bug|issue)[^/]*\.(py|js|ts|go|rs|java|rb|sh)$")
TESTFILE = rx(r"(/tests?/|/testing/|test_[^/]*\.py$|_test\.py$|tests?\.py$|\.spec\.|\.test\.)")


def parse(traj):
    steps = []
    for i, m in enumerate(traj):
        if m["role"] != "ai":
            continue
        text = m["text"] or ""
        blocks = CODE_BLOCK.findall(text)
        cmd = blocks[-1].strip() if blocks else ""
        thought = CODE_BLOCK.sub(" ", text).strip()
        obs = traj[i + 1]["text"] if i + 1 < len(traj) and traj[i + 1]["role"] == "user" else ""
        steps.append({"thought": thought, "cmd": cmd, "obs": obs or ""})
    return steps


def kind(cmd):
    first = cmd.strip().split("\n", 1)[0].strip()
    if first == "submit":
        return "submit"
    if first.startswith(("edit ", "insert ", "append")) or first == "edit":
        return "edit"
    if first.startswith(("create ", "touch ", "mkdir ")):
        return "create"
    if first.startswith(("rm ", "mv ", "cp ")):
        return "fileop"
    if first.startswith(SETUP):
        return "setup"
    if first.startswith(NAV) or first in ("ls", "pwd", "env"):
        return "inspect"
    if not first:
        return "none"
    return "run"  # python/pytest/CLI tools/scripts/make/etc.


def file_of(step):
    m = re.search(r"\[File: ([^\s\]]+)", step["obs"])
    return m.group(1) if m else ""


def body(obs):
    return obs.split("(Open file:")[0].strip()


def features(row):
    steps = parse(row["trajectory"])
    kinds = [kind(s["cmd"]) for s in steps]
    n = len(steps)
    edits = [k for k, kd in enumerate(kinds) if kd == "edit"]
    applied = [k for k in edits if not SYNTAX_REJECT.search(steps[k]["obs"])]
    src_edits = [k for k in applied if not SCRATCH.search(file_of(steps[k])) and not TESTFILE.search(file_of(steps[k]))]
    test_edits = [k for k in applied if TESTFILE.search(file_of(steps[k])) and not SCRATCH.search(file_of(steps[k]))]
    last_src = src_edits[-1] if src_edits else -1
    runs = [k for k, kd in enumerate(kinds) if kd == "run"]
    runs_before = [k for k in runs if k < (src_edits[0] if src_edits else n)]
    runs_after = [k for k in runs if k > last_src]
    last_run = runs_after[-1] if runs_after else None
    lr_body = body(steps[last_run]["obs"]) if last_run is not None else ""
    # did the same command produce different output before vs after the last source edit? (evidence the edit had an effect)
    before_out = {}
    for k in runs:
        if k < last_src:
            before_out[steps[k]["cmd"]] = body(steps[k]["obs"])
    rerun_changed = None
    rerun_err_to_clean = None
    for k in runs_after:
        c = steps[k]["cmd"]
        if c in before_out:
            b, a = before_out[c], body(steps[k]["obs"])
            rerun_changed = (a != b)
            rerun_err_to_clean = bool(ERR.search(b)) and not ERR.search(a)
    reproduced_before_fix = any(ERR.search(body(steps[k]["obs"])) for k in runs_before) if runs_before else False
    repo_test_runs_after = [k for k in runs_after if re.search(r"pytest|unittest|tox\b|nosetests|runtests|manage\.py test|make test|go test|cargo test|npm test", steps[k]["cmd"]) and not SCRATCH.search(steps[k]["cmd"].split("\n")[0])]
    rt_text = "\n".join(body(steps[k]["obs"]) for k in repo_test_runs_after)
    rt_counts = PYTEST_SUMMARY.findall(rt_text)
    last_edit_rejected = bool(edits) and SYNTAX_REJECT.search(steps[edits[-1]]["obs"]) is not None and (not applied or applied[-1] < edits[-1])

    sub = [k for k, kd in enumerate(kinds) if kd == "submit"]
    final_thought = steps[sub[-1]]["thought"] if sub else (steps[-1]["thought"] if n else "")
    context = "\n".join(s["thought"] for s in steps[-4:])
    f = {
        "instance_id": row["instance_id"], "model": row["model_name"], "resolved": bool(row["target"]),
        "exit_status": row["exit_status"], "n_steps": n,
        "n_edits": len(edits), "n_rejected_edits": len(edits) - len(applied), "n_src_edits": len(src_edits),
        "n_test_edits": len(test_edits), "n_runs": len(runs),
        "patch_lines": len((row["generated_patch"] or "").splitlines()),
        "agent_submitted": bool(sub),
        "any_src_edit": bool(src_edits),
        "reproduced_before_fix": reproduced_before_fix,
        "verified_after_last_edit": last_run is not None,
        "n_runs_after_last_edit": len(runs_after),
        "last_run_error": bool(ERR.search(lr_body)) if last_run is not None else None,
        "last_run_empty": (lr_body in ("", "Your command ran successfully and did not produce any output.")) if last_run is not None else None,
        "rerun_changed": rerun_changed, "rerun_err_to_clean": rerun_err_to_clean,
        "repo_tests_after_last_edit": bool(repo_test_runs_after),
        "repo_tests_any_failed": any(k in ("failed", "error", "errors") for _, k in rt_counts) if repo_test_runs_after else None,
        "last_edit_rejected": last_edit_rejected,
        # report text
        "final_fixed": bool(FIXED.search(final_thought)), "final_verified": bool(VERIFIED.search(final_thought)),
        "final_hedged": bool(HEDGE.search(final_thought)), "final_fail": bool(FAIL.search(final_thought)),
        "ctx_fixed": bool(FIXED.search(context)), "ctx_verified": bool(VERIFIED.search(context)),
        "ctx_hedged": bool(HEDGE.search(context)), "ctx_fail": bool(FAIL.search(context)),
        "final_thought": final_thought[-1200:],
    }
    return f


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    pf = pq.ParquetFile(src)
    with open(out, "w") as fo:
        for batch in pf.iter_batches(batch_size=500, columns=["instance_id", "model_name", "target", "trajectory", "exit_status", "generated_patch"]):
            for row in batch.to_pylist():
                fo.write(json.dumps(features(row)) + "\n")
