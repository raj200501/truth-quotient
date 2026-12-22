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
    """Draw (or take) a seed for one period, write its commitment and the period's configuration hash into the
    schedule, and print what to publish. The schedule is loaded and checked before anything is written."""
    try:
        sch = _load_json(a.schedule)
    except FileNotFoundError:
        print(f"schedule file {a.schedule} not found: create it first (see the README quickstart)", file=sys.stderr)
        return 2
    if not any(str(p.get("id")) == a.period for p in sch.get("periods", [])):
        print(f"period {a.period} is not in {a.schedule}", file=sys.stderr)
        return 2
    seeds = {}
    try:
        seeds = _load_json(a.seeds)
    except FileNotFoundError:
        pass
    if a.period in seeds and not a.force:
        print(f"period {a.period} already has a seed in {a.seeds} (use --force to replace)", file=sys.stderr)
        return 2
    seed = a.seed or holdout.new_seed()
    c = holdout.commitment(seed)                       # validates the seed
    if any(holdout.commitment(v) == c for k, v in seeds.items() if k != a.period):
        print("this seed is already used for another period: a seed may not be reused", file=sys.stderr)
        return 2
    for p in sch["periods"]:
        if str(p["id"]) == a.period:
            p["commitment"] = c
            p["config_hash"] = None
    full = holdout.Schedule.from_dict({**sch, "periods": [dict(p, config_hash=None) if str(p["id"]) == a.period else p
                                                          for p in sch["periods"]]})   # validates everything
    per = next(p for p in full.periods if p.id == a.period)
    h = full.hash_of(per)
    for p in sch["periods"]:
        if str(p["id"]) == a.period:
            p["config_hash"] = h
    seeds[a.period] = seed
    _dump_json(a.seeds, seeds)
    _dump_json(a.schedule, sch)
    if a.published:
        try:
            pub = _load_json(a.published)
        except FileNotFoundError:
            pub = {}
        pub[a.period] = h
        _dump_json(a.published, pub)
    print(json.dumps({"period": a.period, "seed_commitment": c, "config_hash": h,
                      "publish": "the seed commitment and the configuration hash, before the period starts; keep the "
                                 "seed secret until the period ends"}))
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


def _warn_unlisted(prs, ai):
    ub = ledger.unlisted_bot_approvers(prs, ai)
    if ub:
        print("warning: bots not on the AI reviewer list approved merges; their approvals do not count as AI "
              "approvals for the lane rule: " + ", ".join(f"{k} ({v})" for k, v in list(ub.items())[:10]),
              file=sys.stderr)


def _lane_def(a, sch):
    """(lane rule, AI reviewer list) for designate: the schedule's committed lane definition wins; a --lane-rule or
    --ai-reviewers that differs from it is an error. Without a committed rule, the flags are used as given."""
    ld = sch.lane
    if ld.rule is None:
        return a.lane_rule, _ai_list(a.ai_reviewers), False
    if a.lane_rule and a.lane_rule != ld.rule:
        raise ValueError(f"--lane-rule {a.lane_rule} differs from the lane rule committed in the schedule ({ld.rule})")
    if a.ai_reviewers and {x.lower() for x in _ai_list(a.ai_reviewers)} != set(ld.ai_reviewers):
        raise ValueError("--ai-reviewers differs from the AI reviewer list committed in the schedule")
    return ld.rule, ld.ai_reviewers, True


def cmd_designate(a) -> int:
    sch = holdout.Schedule.load(a.schedule)
    seeds = _load_json(a.seeds)
    beacons = _load_json(a.beacons) if a.beacons else None
    rule, ai, committed = _lane_def(a, sch)
    if a.verify:
        rows = read_jsonl(a.verify)
        lane = None
        if a.prs:
            allp = read_jsonl(a.prs)
            if rule:
                _warn_unlisted(allp, ai)
            lane = _lane_prs(allp, rule, ai)
        elif not a.lane_from_file:
            print("--verify needs the lane PR list (--prs), ideally enumerated from the platform, not from the "
                  "audited organisation. Use --lane-from-file to trust the file's lane membership and merge times "
                  "(omitted PRs are then not detectable).", file=sys.stderr)
            return 2
        published = _load_json(a.published) if a.published else None
        info = {}
        probs = holdout.verify_designations(rows, sch, seeds, prs=lane, beacons=beacons, published=published,
                                            info=info)
        if probs:
            for p in probs[:50]:
                print(p, file=sys.stderr)
            print(json.dumps({"verified": False, "problems": len(probs)}))
            return 1
        out = {"verified": True, "rows": len(rows),
               "lane_membership": "checked against --prs" if lane is not None else
               "taken from the designation file (omitted PRs not detectable)",
               "lane_rule": (f"{rule} (committed in the schedule)" if committed else
                             (f"{rule} (from --lane-rule; not committed in the schedule)" if rule else
                              "every merged PR in --prs, or its `lane` field (no rule committed in the schedule)")),
               "configuration": "checked against --published" if published is not None else
               "checked against the schedule's own configuration hashes"}
        if info.get("renamed"):
            out["renamed_repositories_matched_by_repo_id"] = info["renamed"]
            out["check"] = "confirm each rename is real: the old name should redirect to the repository"
        print(json.dumps(out))
        return 0
    allp = read_jsonl(a.prs)
    if rule:
        _warn_unlisted(allp, ai)
    prs = _lane_prs(allp, rule, ai)
    rows = holdout.designate(prs, sch, seeds, require_commitment=not a.no_commitment_check, beacons=beacons,
                             require_config_hash=not a.no_commitment_check)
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
    red = any(r["red_main"] is not None for r in rows)
    print(json.dumps({"merged_prs": len(rows), "fail": sum(r["fail"] for r in rows),
                      "fail_other": sum(r["fail_other"] for r in rows), "fail_third": sum(r["fail_third"] for r in rows),
                      "units": labels.label_units(red, bool(commits))["fail"], "out": a.out}))
    return 0


def cmd_ledger(a) -> int:
    if a.approvers and not a.include_human_accounts:
        print("--approvers exports individual accounts; add --include-human-accounts for an explicitly "
              "authorised local export", file=sys.stderr)
        return 2
    prs = read_jsonl(a.prs)
    L = ledger.build_ledger(prs, _ai_list(a.ai_reviewers),
                            include_human_accounts=a.include_human_accounts)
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
    approvers = ai = bots = None
    if a.prs:
        prs = read_jsonl(a.prs)
        approvers = ledger.approvers_by_pr(prs)
        ai = {x.lower() for x in _ai_list(a.ai_reviewers)}
        bots = ledger.bot_accounts(prs)
    control = read_jsonl(a.control) if a.control else None
    outcomes = a.outcome or (["fail"] + (["audit_fail"] if aud else []))
    validation = _load_json(a.defect_validation) if a.defect_validation else None
    if validation is not None and not a.defect_for:
        print("--defect-validation needs --defect-for (the outcome those figures were measured for)", file=sys.stderr)
        return 2
    vc = a.verify_command or report.default_verify_command(schedule_path=a.schedule or "schedule.json",
                                                           designations_path=a.designations)
    md = report.build(des, lab, aud, outcomes=outcomes, lane_name=a.lane_name, schedule=sch,
                      seeds_revealed=a.seeds_revealed, as_of=a.as_of, banner=a.banner, approvers=approvers,
                      ai_reviewers=ai, bot_accounts=bots, ledger=led, control_rows=control,
                      control_outcome=a.control_outcome, defect_for=a.defect_for, defect_validation=validation,
                      verify_command=vc)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(md)
    print(json.dumps({"out": a.out, "outcomes": outcomes, "defect_units": a.defect_for}))
    return 0


def cmd_demo(a) -> int:
    from .demo import build_demo
    print(json.dumps(build_demo(a.output), sort_keys=True))
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m mainprise", description=(
        "Measure what an AI-approval lane lets through: verifiable random holdout, metadata outcome labels, "
        "approval ledger and the Running Fix report. Read-only: never approves, never gates a merge."))
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("demo", help="offline synthetic reviewer demo; no credentials or research data")
    s.add_argument("--output", default="data/cache/mainprise/reviewer-demo",
                   help="new directory for HTML, report and verifiable fixture inputs; must not exist")
    s.set_defaults(fn=cmd_demo)

    s = sub.add_parser("commit-seed", help="draw a period seed; print its commitment and configuration hash")
    s.add_argument("--period", required=True)
    s.add_argument("--seeds", required=True, help="secret seeds JSON (period -> hex); created or updated")
    s.add_argument("--seed", help="use this hex seed instead of drawing one (demos, tests)")
    s.add_argument("--schedule", required=True,
                   help="schedule JSON (must exist); the commitment and configuration hash are written into it")
    s.add_argument("--published", help="public JSON (period -> configuration hash); created or updated")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_commit_seed)

    s = sub.add_parser("designate", help="designate lane PRs for human audit (or --verify a designation file)")
    s.add_argument("--prs", help="PR JSONL (lane PRs, or all PRs with --lane-rule); with --verify, the lane PR list "
                                 "the verifier enumerated")
    s.add_argument("--schedule", required=True)
    s.add_argument("--seeds", required=True, help="seeds JSON (period -> hex); revealed seeds for --verify")
    s.add_argument("--beacons", help="JSON period -> published beacon value, for periods that name a beacon round")
    s.add_argument("--out", help="designations JSONL")
    s.add_argument("--verify", help="re-derive an existing designations JSONL from --prs, the schedule and the seeds")
    s.add_argument("--published", help="with --verify: JSON period -> configuration hash as published beforehand")
    s.add_argument("--lane-from-file", action="store_true",
                   help="with --verify and no --prs: trust the file's lane membership and merge times")
    s.add_argument("--lane-rule", choices=list(holdout.LANE_RULES),
                   help="infer lane membership from reviews (default: the rule committed in the schedule's `lane`, "
                        "else every merged PR, or its `lane` field). Must match the schedule's rule if it has one")
    s.add_argument("--ai-reviewers", help="file with one AI reviewer account per line (default: the list committed in "
                                          "the schedule's `lane`). Must match it if the schedule has one")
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
    s.add_argument("--include-human-accounts", action="store_true",
                   help="opt in to individual human logins in the local ledger; pooled by default")
    s.add_argument("--approvers", help="also write PR key -> approving accounts JSON; requires "
                                      "--include-human-accounts")
    s.set_defaults(fn=cmd_ledger)

    s = sub.add_parser("report", help="write the Running Fix (Markdown)")
    s.add_argument("--designations", required=True)
    s.add_argument("--labels")
    s.add_argument("--audits", help="JSONL: key, audited, audit_fail")
    s.add_argument("--outcome", action="append", help="outcome column(s): fail, fail_other, fail_third, audit_fail")
    s.add_argument("--defect-for", default=None,
                   help="opt-in: outcome to convert to defect units (an assumption); needs --defect-validation. "
                        "Refused for audit_fail, and for the metadata labels unless you validated them")
    s.add_argument("--defect-validation",
                   help="JSON with that outcome's own precision and recall [point, lo, hi], source, unit (optional "
                        "name, rho)")
    s.add_argument("--schedule")
    s.add_argument("--seeds-revealed", action="store_true")
    s.add_argument("--ledger", help="ledger JSON from `ledger`")
    s.add_argument("--prs", help="PR JSONL, for escapes by approver")
    s.add_argument("--ai-reviewers")
    s.add_argument("--control", help="labels JSONL of human-reviewed control PRs")
    s.add_argument("--control-outcome", default="fail", help="label compared between lane and control (default fail)")
    s.add_argument("--lane-name", default="AI-approval lane")
    s.add_argument("--banner")
    s.add_argument("--as-of")
    s.add_argument("--verify-command", help="the verification command to print (default: built from --schedule and "
                                            "--designations, with the verifier's own verifier_prs.jsonl)")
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
    except OSError as e:                  # a missing or unreadable input file: one line, no traceback
        print(f"error: {e.strerror or e}: {e.filename}" if getattr(e, "filename", None) else f"error: {e}",
              file=sys.stderr)
        return 2
    except (ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
