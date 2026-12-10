"""Command line: python -m mainprise {commit-seed, designate, label, ledger, report}. JSONL in, JSONL / JSON / Markdown out."""
from __future__ import annotations

import argparse
import json
import sys

from . import holdout, labels, ledger, report
from ._util import read_jsonl, write_jsonl


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _dump_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.write("\n")


def _ai_list(path):
    if not path:
        return ledger.DEFAULT_AI_REVIEWERS
    with open(path, encoding="utf-8") as f:
        return tuple(line.strip() for line in f if line.strip() and not line.startswith("#"))


def cmd_commit_seed(a) -> int:
    seeds = {}
    try:
        seeds = _load_json(a.seeds)
    except FileNotFoundError:
        pass
    if a.period in seeds and not a.force:
        print(f"period {a.period} already has a seed in {a.seeds} (use --force to replace)", file=sys.stderr)
        return 2
    seed = a.seed or holdout.new_seed()
    seeds[a.period] = seed
    _dump_json(a.seeds, seeds)
    c = holdout.commitment(seed)
    if a.schedule:
        sch = _load_json(a.schedule)
        for p in sch.get("periods", []):
            if str(p["id"]) == a.period:
                p["commitment"] = c
        _dump_json(a.schedule, sch)
    print(json.dumps({"period": a.period, "commitment": c, "publish": "commitment only; keep the seed secret until "
                      "the period ends"}))
    return 0


def _lane_prs(prs, rule, ai):
    out = []
    for p in prs:
        if not p.get("merged_at"):
            continue
        if rule:
            if ledger.in_lane(p, {x.lower() for x in ai}, rule):
                out.append(p)
        elif p.get("lane", True):
            out.append(p)
    return out


def cmd_designate(a) -> int:
    sch = holdout.Schedule.load(a.schedule)
    seeds = _load_json(a.seeds)
    if a.verify:
        rows = read_jsonl(a.verify)
        probs = holdout.verify_designations(rows, sch, seeds)
        if probs:
            for p in probs[:50]:
                print(p, file=sys.stderr)
            print(json.dumps({"verified": False, "problems": len(probs)}))
            return 1
        print(json.dumps({"verified": True, "rows": len(rows)}))
        return 0
    prs = _lane_prs(read_jsonl(a.prs), a.lane_rule, _ai_list(a.ai_reviewers))
    rows = holdout.designate(prs, sch, seeds, require_commitment=not a.no_commitment_check)
    write_jsonl(a.out, rows)
    print(json.dumps({"lane_prs": len(rows), "designated": sum(r["designated"] for r in rows),
                      "realised_share": round(holdout.realised_share(rows), 4), "out": a.out}))
    return 0


def cmd_label(a) -> int:
    prs = read_jsonl(a.prs)
    commits = read_jsonl(a.commits) if a.commits else None
    statuses = read_jsonl(a.statuses) if a.statuses else None
    rows = labels.label_prs(prs, commits, statuses, as_of=a.as_of, window_days=a.window_days)
    write_jsonl(a.out, rows)
    print(json.dumps({"merged_prs": len(rows), "fail": sum(r["fail"] for r in rows),
                      "fail_other": sum(r["fail_other"] for r in rows), "fail_third": sum(r["fail_third"] for r in rows),
                      "units": labels.LABEL_UNITS["fail"], "out": a.out}))
    return 0


def cmd_ledger(a) -> int:
    prs = read_jsonl(a.prs)
    L = ledger.build_ledger(prs, _ai_list(a.ai_reviewers))
    _dump_json(a.out, L)
    if a.approvers:
        _dump_json(a.approvers, ledger.approvers_by_pr(prs))
    print(json.dumps({k: L[k] for k in ("prs", "merged_prs", "merges", "ai_only_merge_share")}))
    return 0


def cmd_report(a) -> int:
    des = read_jsonl(a.designations)
    lab = read_jsonl(a.labels) if a.labels else None
    aud = read_jsonl(a.audits) if a.audits else None
    sch = holdout.Schedule.load(a.schedule) if a.schedule else None
    led = _load_json(a.ledger) if a.ledger else None
    approvers = ai = None
    if a.prs:
        approvers = ledger.approvers_by_pr(read_jsonl(a.prs))
        ai = {x.lower() for x in _ai_list(a.ai_reviewers)}
    control = read_jsonl(a.control) if a.control else None
    outcomes = a.outcome or (["fail"] + (["audit_fail"] if aud else []))
    md = report.build(des, lab, aud, outcomes=outcomes, lane_name=a.lane_name, schedule=sch,
                      seeds_revealed=a.seeds_revealed, as_of=a.as_of, banner=a.banner, approvers=approvers,
                      ai_reviewers=ai, ledger=led, control_rows=control, defect_for=a.defect_for)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(md)
    print(json.dumps({"out": a.out, "outcomes": outcomes}))
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m mainprise", description=(
        "Measure what an AI-approval lane lets through: verifiable random holdout, metadata outcome labels, "
        "approval ledger and the Running Fix report. Read-only: never approves, never gates a merge."))
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("commit-seed", help="draw a period seed and print its public commitment")
    s.add_argument("--period", required=True)
    s.add_argument("--seeds", required=True, help="secret seeds JSON (period -> hex); created or updated")
    s.add_argument("--seed", help="use this hex seed instead of drawing one (demos, tests)")
    s.add_argument("--schedule", help="also write the commitment into this schedule JSON")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_commit_seed)

    s = sub.add_parser("designate", help="designate lane PRs for human audit (or --verify a designation file)")
    s.add_argument("--prs", help="PR JSONL (lane PRs, or all PRs with --lane-rule)")
    s.add_argument("--schedule", required=True)
    s.add_argument("--seeds", required=True, help="revealed seeds JSON")
    s.add_argument("--out", help="designations JSONL")
    s.add_argument("--verify", help="re-derive and check an existing designations JSONL")
    s.add_argument("--lane-rule", choices=["ai_only_approved", "no_human_approval"],
                   help="infer lane membership from reviews (default: every merged PR, or its `lane` field)")
    s.add_argument("--ai-reviewers", help="file with one AI reviewer account per line")
    s.add_argument("--no-commitment-check", action="store_true", help=argparse.SUPPRESS)
    s.set_defaults(fn=cmd_designate)

    s = sub.add_parser("label", help="30-day revert / fix-forward / red-main labels from metadata")
    s.add_argument("--prs", required=True, help="all PRs of the repositories (JSONL)")
    s.add_argument("--commits", help="main-branch commits JSONL")
    s.add_argument("--statuses", help="CI statuses JSONL")
    s.add_argument("--as-of", help="ISO time the data were taken (marks incomplete 30-day windows)")
    s.add_argument("--window-days", type=float, default=labels.WINDOW_DAYS)
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_label)

    s = sub.add_parser("ledger", help="approval ledger from review metadata")
    s.add_argument("--prs", required=True)
    s.add_argument("--ai-reviewers", help="file with one AI reviewer account per line")
    s.add_argument("--out", required=True, help="ledger JSON")
    s.add_argument("--approvers", help="also write PR key -> approving accounts JSON")
    s.set_defaults(fn=cmd_ledger)

    s = sub.add_parser("report", help="write the Running Fix (Markdown)")
    s.add_argument("--designations", required=True)
    s.add_argument("--labels")
    s.add_argument("--audits", help="JSONL: key, audited, audit_fail")
    s.add_argument("--outcome", action="append", help="outcome column(s): fail, fail_other, fail_third, audit_fail")
    s.add_argument("--defect-for", default="fail", help="outcome converted to defect units (assumption)")
    s.add_argument("--schedule")
    s.add_argument("--seeds-revealed", action="store_true")
    s.add_argument("--ledger", help="ledger JSON from `ledger`")
    s.add_argument("--prs", help="PR JSONL, for escapes by approver")
    s.add_argument("--ai-reviewers")
    s.add_argument("--control", help="labels JSONL of human-reviewed control PRs")
    s.add_argument("--lane-name", default="AI-approval lane")
    s.add_argument("--banner")
    s.add_argument("--as-of")
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_report)
    return ap


def main(argv=None) -> int:
    a = parser().parse_args(argv)
    if a.cmd == "designate" and not a.verify and not (a.prs and a.out):
        print("designate needs --prs and --out (or --verify)", file=sys.stderr)
        return 2
    try:
        return a.fn(a)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
