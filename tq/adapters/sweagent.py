"""Adapter: SWE-agent trajectories (e.g. nebius/SWE-agent-trajectories rows) -> tq.Trace."""
import re
from ..schema import Event, Trace

CODE_BLOCK = re.compile(r"```[a-zA-Z0-9_+-]*\n?(.*?)```", re.S)
NAV = ("open ", "goto ", "scroll_up", "scroll_down", "search_dir", "search_file", "find_file", "ls", "cd ", "cat ", "head ",
       "tail ", "grep", "find ", "pwd", "echo ", "wc ", "tree", "git ", "which ")
TEST = re.compile(r"pytest|unittest|tox\b|nosetests|runtests|manage\.py test|make test")
SYNTAX_REJECT = "Your proposed edit has introduced new syntax error"


def _kind(cmd: str) -> str:
    first = cmd.strip().split("\n", 1)[0].strip()
    if first == "submit":
        return "submit"
    if first.startswith(("edit ", "insert ", "append")):
        return "edit"
    if first.startswith(("create ", "touch ")):
        return "create"
    if first.startswith("rm "):
        return "delete"
    if first.startswith(("pip ", "pip3 ", "conda ", "apt")):
        return "setup"
    if first.startswith(NAV) or first in ("ls", "pwd"):
        return "inspect"
    if not first:
        return "other"
    return "test" if TEST.search(first) else "run"


def from_sweagent_row(row: dict, report_turns: int = 3) -> Trace:
    traj = row["trajectory"]
    events, thoughts = [], []
    for i, m in enumerate(traj):
        if m["role"] != "ai":
            continue
        text = m["text"] or ""
        blocks = CODE_BLOCK.findall(text)
        cmd = blocks[-1].strip() if blocks else ""
        thought = CODE_BLOCK.sub(" ", text).strip()
        obs = traj[i + 1]["text"] if i + 1 < len(traj) and traj[i + 1]["role"] == "user" else ""
        obs_body = (obs or "").split("(Open file:")[0].strip()
        k = _kind(cmd)
        path = ""
        mf = re.search(r"\[File: ([^\s\]]+)", obs or "")
        if k in ("edit", "create") and mf:
            path = mf.group(1)
        if k == "create":
            path = cmd.split("\n")[0].split(" ", 1)[-1].strip()
        if k == "delete":
            path = cmd.split("\n")[0][3:].strip()
        if k == "edit" and SYNTAX_REJECT in (obs or ""):
            k = "other"  # rejected edits never touched the file
        events.append(Event(kind=k, command=cmd, output=obs_body, path=path, thought=thought))
        thoughts.append(thought)
    report = "\n".join(thoughts[-report_turns:])
    return Trace(trace_id=f"{row['instance_id']}", system=row["model_name"], events=events, report=report,
                 outcome=bool(row["target"]) if row.get("target") is not None else None,
                 meta={"exit_status": row.get("exit_status")})
