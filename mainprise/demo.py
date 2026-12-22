"""Offline reviewer demo using the production holdout, estimator and report builder.

All PRs, approvals and audit verdicts are authored fixtures. No network, credentials,
research downloads or Lean installation are used. The fixed public seed is for demos only.
"""
from __future__ import annotations

import hashlib
import html
import json
import shlex
import shutil
import tempfile
from pathlib import Path

from . import estimate, holdout, ledger, report
from ._util import iso, read_jsonl, write_jsonl

PERIOD = "synthetic-2026-01"
AI_REVIEWER = "demo-reviewer[bot]"
DEMO_SEED = hashlib.sha256(b"mainprise-public-reviewer-demo-v1").hexdigest()
UNITS = "synthetic audit units: authored fixture verdicts, not human observations"


def fixture_prs() -> list[dict]:
    """A fixed stream with both AI-only and human-approved merged PRs."""
    start = holdout.to_ts("2026-01-01T12:00:00Z")
    prs = []
    for number in range(1, 241):
        merged = start + number * 3600
        reviews = [{"user": AI_REVIEWER, "user_type": "Bot", "state": "APPROVED",
                    "submitted_at": iso(merged - 120)}]
        if number % 5 == 0:
            reviews.append({"user": "demo-human", "user_type": "User", "state": "APPROVED",
                            "submitted_at": iso(merged - 60)})
        prs.append({"repo": "demo/app", "number": number, "agent": "demo-agent",
                    "title": f"Synthetic change {number}", "merged_at": iso(merged), "reviews": reviews})
    return prs


def _json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def _fixture_failure(key: str) -> bool:
    # Authored positive and negative examples, independent of the holdout seed.
    # These deliberately simple fixture verdicts have no production interpretation.
    return int(key.rsplit("#", 1)[1]) % 7 == 0


def _verify_from_disk(root: Path) -> dict:
    """Read written inputs back; derive membership again from the PR review metadata."""
    schedule = holdout.Schedule.load(root / "schedule.json")
    seeds = json.loads((root / "seeds.json").read_text(encoding="utf-8"))
    published = json.loads((root / "published.json").read_text(encoding="utf-8"))
    prs = read_jsonl(root / "prs.jsonl")
    lane = [p for p in prs if ledger.in_lane(p, set(schedule.lane.ai_reviewers), schedule.lane.rule)]
    rows = read_jsonl(root / "designations.jsonl")
    problems = holdout.verify_designations(rows, schedule, seeds, prs=lane, published=published)
    changed = [dict(r) for r in rows]
    changed[0]["designated"] = not changed[0]["designated"]
    changed_problems = holdout.verify_designations(changed, schedule, seeds, prs=lane, published=published)
    missing = rows[1:]
    missing_problems = holdout.verify_designations(missing, schedule, seeds, prs=lane, published=published)
    result = {
        "intact_verified": not problems,
        "changed_designation_rejected": bool(changed_problems),
        "missing_lane_pr_rejected": bool(missing_problems),
        "intact_problems": problems,
        "changed_designation_problems": changed_problems,
        "missing_lane_pr_problems": missing_problems,
        "scope": "Fixture selection integrity only. Does not validate outcomes or platform completeness.",
    }
    if not all(result[k] for k in ("intact_verified", "changed_designation_rejected", "missing_lane_pr_rejected")):
        raise ValueError("reviewer demo integrity checks failed")
    write_jsonl(root / "tampered-designations.jsonl", changed)
    write_jsonl(root / "missing-designations.jsonl", missing)
    _json(root / "verification.json", result)
    return result


def _page(summary: dict, audits: list[dict], command: str) -> str:
    esc = html.escape
    cards = "".join(
        f"<article><strong>{esc(str(value))}</strong><span>{esc(label)}</span></article>"
        for value, label in (
            (summary["lane_prs"], "AI-only lane PRs"),
            (summary["audited"], "Synthetic audits"),
            (summary["escapes"], "Synthetic escapes found"),
            (f'{summary["per_1000"]:.1f}', "Escapes per 1,000 lane PRs"),
        )
    )
    rows = "".join(
        f"<tr><td>{esc(a['key'])}</td><td>{'Escape' if a['audit_fail'] else 'No escape'}</td></tr>"
        for a in audits
    )
    lo, hi = summary["interval_95_per_1000"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mainprise | Offline reviewer demo</title>
<style>
:root{{font-family:system-ui,sans-serif;color:#142331;background:#f4f6f8;line-height:1.55}}
body{{max-width:1050px;margin:auto;padding:32px 24px}}h1{{font-size:clamp(2rem,5vw,3.4rem);line-height:1.12}}
h2{{margin-top:2rem}}.notice{{padding:16px;border:2px solid #926000;background:#fff4d8;border-radius:8px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:24px 0}}
article{{background:white;padding:20px;border:1px solid #cbd5df;border-radius:8px}}
article strong{{display:block;font-size:2rem}}article span{{display:block}}a{{color:#004c91}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#152532;color:#f3f7fa;padding:16px;border-radius:8px}}
table{{border-collapse:collapse;width:100%;background:white}}td,th{{padding:10px 14px;border-bottom:1px solid #cbd5df;text-align:left}}
.small{{color:#46596a}}details{{margin:24px 0}}:focus-visible{{outline:3px solid #005fcc;outline-offset:3px}}
</style></head><body>
<p class="small">MAINPRISE / REVIEWER DEMO</p>
<h1>Measure what an AI approval lane lets through.</h1>
<p>Randomly select merged PRs for audit, report escaped failures with uncertainty,
and let a reviewer re-derive the selection.</p>
<p class="notice"><strong>SYNTHETIC DEMO.</strong> Every PR, approval and verdict on this page is an authored
fixture. No customer ran this pilot. The seed is public. These are not production quality measurements.</p>
<section class="cards" aria-label="Synthetic audit results">{cards}</section>
<p><strong>95% interval: {lo:.1f} to {hi:.1f} escapes per 1,000 lane PRs</strong>, in {esc(UNITS)}.
The estimate comes from designated PRs; it does not count every unobserved PR as a pass.
This demo uses a 25% audit share for visibility; it is not a recommended pilot setting.</p>
<h2>What a reviewer can check</h2>
<ol><li>The committed lane rule selects PRs with an AI approval and no human approval.</li>
<li>The revealed seed and sealed schedule reproduce the intact selection.</li>
<li>Flipping a designation or omitting a lane PR produces verification discrepancies.</li></ol>
<p><a href="verification.json">Read the actual integrity-check results</a>.
These checks concern selection integrity; they do not establish that audit verdicts are correct.</p>
<pre>{esc(command)}</pre>
<h2>Inspect the evidence</h2>
<p><a href="running_fix.md">Full Running Fix report</a> · <a href="summary.json">Computed summary</a> ·
<a href="prs.jsonl">Fixture PR metadata</a> · <a href="designations.jsonl">Selection</a> ·
<a href="audits.jsonl">Synthetic verdicts</a> · <a href="audit_queue.jsonl">Unfilled audit queue</a> ·
<a href="ledger.json">Ledger with human reviewers pooled</a> ·
<a href="schedule.json">Sealed schedule</a> · <a href="published.json">Published hashes</a> ·
<a href="seeds.json">Public demo seed</a></p>
<details><summary>Inspect every synthetic audit verdict</summary>
<table><thead><tr><th scope="col">PR</th><th scope="col">Authored verdict</th></tr></thead><tbody>{rows}</tbody></table></details>
<h2>The decision this helps a team make</h2>
<p>Understand the observed quality of an existing approval lane, its uncertainty and its audit cost before changing
review policy. Mainprise casts no approvals and performs no merges. A real pilot needs secret seed custody or a
future public beacon, complete lane enumeration, human audit verdicts and mature outcome windows.</p>
<p class="small">The full report states the assumptions of its intervals and anytime-valid bound.
This demo is not evidence of customer demand, production effectiveness or a lane meeting an error budget.</p>
</body></html>
"""


def build_demo(output: str | Path) -> dict:
    """Write a fresh, self-contained demo directory; refuse to overwrite any existing path.

    The files are written to a hidden sibling directory and moved into place only once every check has
    passed, so a failed run leaves nothing at `output`.  The files name each other by relative paths, so the
    folder can be moved or shared without revealing where it was built."""
    final = Path(output).expanduser().resolve()
    if final.exists() or final.is_symlink():
        raise FileExistsError(f"refusing to overwrite existing path: {final}")
    final.parent.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix=f".{final.name}.partial-", dir=final.parent))
    try:
        summary = _write_demo(root)
        if final.exists() or final.is_symlink():
            raise FileExistsError(f"refusing to overwrite existing path: {final}")
        root.rename(final)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return {**summary, "output": str(final), "open": str(final / "index.html")}


def _write_demo(root: Path) -> dict:
    prs = fixture_prs()
    ai = {AI_REVIEWER}
    lane = [p for p in prs if ledger.in_lane(p, ai, "ai_only_approved")]
    seeds = {PERIOD: DEMO_SEED}
    schedule_dict = holdout.seal_dict({
        "periods": [{"id": PERIOD, "start": "2026-01-01T00:00:00Z", "end": "2026-02-01T00:00:00Z",
                     "share": 0.25, "cap": None, "commitment": holdout.commitment(DEMO_SEED)}],
        "lane": {"rule": "ai_only_approved", "ai_reviewers": [AI_REVIEWER]},
    })
    schedule = holdout.Schedule.from_dict(schedule_dict)
    published = {p.id: p.config_hash for p in schedule.periods}
    designations = holdout.designate(lane, schedule, seeds, require_config_hash=True)
    audits = [{"key": d["key"], "audited": True, "audit_fail": _fixture_failure(d["key"])}
              for d in designations if d["designated"]]
    _json(root / "schedule.json", schedule_dict)
    _json(root / "published.json", published)
    _json(root / "seeds.json", seeds)
    write_jsonl(root / "prs.jsonl", prs)
    write_jsonl(root / "designations.jsonl", designations)
    write_jsonl(root / "audits.jsonl", audits)
    write_jsonl(root / "audit_queue.jsonl",
                ({"key": a["key"], "audited": False, "audit_fail": None} for a in audits))
    verification = _verify_from_disk(root)
    merged = report.merge_rows(designations, audits=audits)
    measured = estimate.escape_rate(merged, "audit_fail", UNITS)
    overall = measured["overall"]
    summary = {
        "schema_version": 1, "data_kind": "synthetic", "customer_pilot": False, "sample_is_secret": False,
        "units": UNITS, "input_prs": len(prs), "lane_prs": len(lane), "holdout_share": 0.25,
        "designated": overall["designated"], "audited": overall["audited"], "escapes": overall["escapes"],
        "per_1000": float(overall["rate"]) * 1000,
        "interval_95_per_1000": [float(overall["lo"]) * 1000, float(overall["hi"]) * 1000],
        "selection_verified": verification["intact_verified"],
    }
    # Relative to the demo folder: run it from inside that folder.
    args = ["python", "-m", "mainprise", "designate",
            "--schedule", "schedule.json", "--seeds", "seeds.json",
            "--verify", "designations.jsonl", "--prs", "prs.jsonl",
            "--published", "published.json"]
    command = shlex.join(args)
    approval_ledger = ledger.build_ledger(prs, ai)
    _json(root / "ledger.json", approval_ledger)
    md = report.build(
        designations, audits=audits, outcomes=("audit_fail",), units={"audit_fail": UNITS},
        lane_name="Synthetic AI-only approval lane", schedule=schedule, seeds_revealed=True,
        as_of="2026-03-15", ledger=approval_ledger, verify_command=command,
        banner="SYNTHETIC DEMO. All PRs, approvals and outcomes are authored fixtures. No customer ran this pilot.",
        notes=["The fixed demo seed was public from the start; never use it for a real audit.",
               "The 25% audit share illustrates the workflow; it is not a recommended pilot setting.",
               "Tampering checks establish selection integrity only, not outcome accuracy or platform completeness."],
    )
    _json(root / "summary.json", summary)
    (root / "running_fix.md").write_text(md, encoding="utf-8")
    (root / "index.html").write_text(_page(summary, audits, command), encoding="utf-8")
    fence = chr(96) * 3
    (root / "README.md").write_text(
        "# Synthetic Mainprise reviewer demo\n\n"
        "Open index.html in a browser, or read running_fix.md. No server is needed.\n\n"
        "Every PR, approval and audit verdict is an authored fixture, not customer evidence.\n"
        "The production holdout, estimator, ledger and report builder generated these files.\n"
        "summary.json contains the computed estimate; verification.json records intact and tampered checks.\n"
        "The public seed is for this demo only. Keep real pilot seeds secret until disclosure.\n\n"
        "Recheck selection, from inside this folder:\n\n" + fence + "sh\n" + command + "\n" + fence + "\n\n"
        "Replace the --verify path with tampered-designations.jsonl or missing-designations.jsonl "
        "to observe a failed check (exit 1).\n",
        encoding="utf-8",
    )
    return summary
