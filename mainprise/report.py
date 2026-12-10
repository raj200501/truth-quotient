"""The Running Fix: a Markdown report of what an AI-approval lane let through, measured on a verifiable random holdout.

Every rate is printed with its units and an interval. The report states what it cannot claim. It never uses the
vocabulary of certification: `render` refuses to emit it (see `_guard`).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from . import __version__
from .estimate import (ALPHA, clopper_pearson, defect_units, drift_check, escape_rate, lane_vs_control,
                       per_approver)
from .labels import LABEL_PRECISION, LABEL_RECALL, LABEL_UNITS

_BANNED = re.compile(r"certif", re.I)


def _clean(s) -> str:
    """User-supplied text (names, banners, notes) with the banned stem redacted."""
    return _BANNED.sub("[term not used]", str(s)) if s is not None else ""


def _guard(md: str) -> str:
    if _BANNED.search(md):
        raise ValueError("report text contains a banned term")
    return md


def f1k(p, d=1) -> str:
    return "n/a" if p is None else f"{1000 * p:.{d}f}"


def pct(p, d=1) -> str:
    return "n/a" if p is None else f"{100 * p:.{d}f}%"


def _shares_text(per_period) -> str:
    vals = sorted({round(v, 6) for p in per_period for v in p["share"].values() if v is not None})
    return ", ".join(pct(v, 1) for v in vals) if vals else "n/a"


def merge_rows(designations: list[dict], labels: list[dict] | None = None, audits: list[dict] | None = None) -> list[dict]:
    """Join designation rows with label rows and audit records on the PR key."""
    lab = {r["key"]: r for r in (labels or [])}
    aud = {r["key"]: r for r in (audits or [])}
    out = []
    for d in designations:
        r = dict(d)
        if d["key"] in lab:
            L = lab[d["key"]]
            for k in ("fail", "fail_other", "fail_third", "revert_30d", "fixforward_30d", "red_main", "label_complete"):
                if k in L:
                    r[k] = L[k]
        if d["key"] in aud:
            A = aud[d["key"]]
            r["audited"] = bool(A.get("audited", True))
            if "audit_fail" in A:
                r["audit_fail"] = A["audit_fail"]
        elif audits is not None and d.get("designated"):
            r["audited"] = False          # designated, but no audit record yet
        out.append(r)
    return out


def build(designations, labels=None, audits=None, *, outcomes=("fail",), units=None, lane_name="AI-approval lane",
          schedule=None, seeds_revealed=False, as_of=None, banner=None, approvers=None, ai_reviewers=None,
          ledger=None, control_rows=None, defect_for="fail", precision=LABEL_PRECISION, recall=LABEL_RECALL,
          notes=None, alpha=ALPHA) -> str:
    """Compute every estimate and render the Running Fix."""
    rows = merge_rows(designations, labels, audits)
    units = dict(LABEL_UNITS, **(units or {}))
    ests = [escape_rate(rows, o, units.get(o, o), alpha) for o in outcomes]
    defect = None
    for e in ests:
        if e["outcome"] == defect_for and e["overall"]["audited"] > 0:
            o = e["overall"]
            if o["method"].startswith("Clopper"):
                defect = defect_units(o["escapes"], o["audited"], precision, recall, alpha)
            else:
                defect = defect_units(o["escapes"], o["audited"], precision, recall, alpha, rate=o["rate"],
                                      rate_ci=(o["lo"], o["hi"]))
            defect["from"] = e["units"]
    control = None
    if control_rows is not None:
        lane_lab = [r for r in rows if r.get(defect_for) is not None]
        control = lane_vs_control(lane_lab, control_rows, defect_for, alpha, units.get(defect_for, defect_for))
    appr = None
    if approvers is not None:
        appr = {o: per_approver(rows, approvers, o, alpha, ai_reviewers) for o in outcomes}
    incomplete = sum(1 for r in rows if r.get("label_complete") is False)
    for e in ests:                     # label outcomes exist for every lane PR: give the lane-wide rate as context
        if e["outcome"].startswith("audit"):
            continue
        v = [bool(r[e["outcome"]]) for r in rows if r.get(e["outcome"]) is not None]
        if v:
            x, n = sum(v), len(v)
            e["lane_wide"] = {"n": n, "x": x, "rate": x / n, "ci": clopper_pearson(x, n, alpha)}
    return render(lane_name=lane_name, estimates=ests, rows=rows, schedule=schedule, seeds_revealed=seeds_revealed,
                  as_of=as_of, banner=banner, defect=defect, control=control, approvers=appr, ledger=ledger,
                  incomplete_labels=incomplete, notes=notes, precision=precision, recall=recall)


def render(*, lane_name, estimates, rows, schedule=None, seeds_revealed=False, as_of=None, banner=None, defect=None,
           control=None, approvers=None, ledger=None, incomplete_labels=0, notes=None, precision=LABEL_PRECISION,
           recall=LABEL_RECALL) -> str:
    L = []
    w = L.append
    conf = int(round(100 * estimates[0]["confidence"])) if estimates else 95
    lane_ats = sorted(r["lane_at"] for r in rows) if rows else []
    if schedule is not None and getattr(schedule, "periods", None):
        from ._util import iso
        span = f"{iso(schedule.periods[0].start)[:10]} to {iso(schedule.periods[-1].end)[:10]} (end exclusive)"
    elif lane_ats:
        span = f"{lane_ats[0][:10]} to {lane_ats[-1][:10]}"
    else:
        span = "n/a"
    w(f"# Running Fix: {_clean(lane_name)}")
    w("")
    if banner:
        for line in _clean(banner).splitlines():
            w(f"> {line}" if line.strip() else ">")
        w("")
    gen = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    w(f"- **Period:** {span}")
    w(f"- **Labels as of:** {_clean(as_of) if as_of else 'not stated'}")
    w(f"- **Produced by:** Mainprise {__version__} on {gen}. Mainprise reads PR metadata only, casts no approvals and "
      f"gates no merges.")
    w("- **Units:** escapes per 1,000 lane PRs, in the label or audit units named on each row. "
      f"Intervals are {conf}%.")
    w("")

    # ---------------------------------------------------------------- headline
    w("## Headline")
    w("")
    w(f"| Outcome (units) | Lane PRs | Holdout share | Designated | Audited | Escapes found | Escapes per 1,000 lane PRs "
      f"| {conf}% interval | Anytime-valid {conf}% upper bound |")
    w("|---|---|---|---|---|---|---|---|---|")
    for e in estimates:
        o = e["overall"]
        w(f"| `{e['outcome']}`: {_clean(e['units'])} | {o['lane_prs']:,} | {_shares_text(e['per_period'])} | "
          f"{o['designated']:,} | {o['audited']:,} | {o['escapes']} | **{f1k(o['rate'])}** | "
          f"{f1k(o['lo'])} to {f1k(o['hi'])} ({o['method']}) | {f1k(e['anytime_valid']['upper'])} |")
    w("")
    for e in estimates:
        o = e["overall"]
        if o["audited"] == 0:
            w(f"- `{e['outcome']}`: no designated PR has been audited yet; no rate can be given.")
            continue
        w(f"- `{e['outcome']}`: the lane admitted {o['lane_prs']:,} PRs. {o['designated']:,} were designated at random "
          f"for a human audit and {o['audited']:,} have an outcome. {o['escapes']} escapes were found: "
          f"{f1k(o['rate'])} per 1,000 lane PRs ({conf}% interval {f1k(o['lo'])} to {f1k(o['hi'])}), in "
          f"{_clean(e['units'])}. Read at any time, the rate is below {f1k(e['anytime_valid']['upper'])} per 1,000 "
          f"with {conf}% confidence.")
        lw = e.get("lane_wide")
        if lw:
            w(f"  - Across all {lw['n']:,} lane PRs, not only the holdout, the label fired on {lw['x']:,}: "
              f"{f1k(lw['rate'])} per 1,000 ({conf}% interval {f1k(lw['ci'][0])} to {f1k(lw['ci'][1])}). Outside the "
              "holdout nobody audits, so this counts only what production surfaced on its own.")
        if o.get("unaudited_designated"):
            w(f"  - {o['unaudited_designated']} designated PRs have no audit outcome yet. If every one of them were an "
              f"escape, the upper end would be {f1k(o.get('hi_if_unaudited_failed'))} per 1,000.")
    w("")

    # ---------------------------------------------------------------- by period
    w("## By period")
    w("")
    for e in estimates:
        w(f"`{e['outcome']}`, {_clean(e['units'])}:")
        w("")
        w(f"| Period | Share | Lane PRs | Designated | Audited | Escapes | Per 1,000 | {conf}% interval | "
          f"Anytime-valid upper after period |")
        w("|---|---|---|---|---|---|---|---|---|")
        path = {p["period"]: p for p in e["anytime_valid"]["path"]}
        for p in e["per_period"]:
            sh = ", ".join(f"{k} {pct(v)}" for k, v in sorted(p["share"].items()))
            cs = path.get(p["period"])
            w(f"| {_clean(p['period'])} | {sh} | {p['lane_prs']:,} | {p['designated']} | {p['audited']} | "
              f"{p['escapes']} | {f1k(p['rate'])} | {f1k(p['lo'])} to {f1k(p['hi'])} ({p['method']}) | "
              f"{f1k(cs['upper']) if cs else 'n/a'} |")
        w("")
    av = estimates[0]["anytime_valid"] if estimates else None
    if av:
        w(f"The anytime-valid bound is a {av['method']}, prior Beta({av['prior_beta'][0]:g}, {av['prior_beta'][1]:g}). "
          "It holds simultaneously at every audit, so the report may be read after every PR without inflating the "
          f"error. It assumes a constant failure rate among audited PRs; {av['note']}.")
        w("")

    # ---------------------------------------------------------------- defect units
    if defect is not None:
        w("## In defect units (an assumption, not a measurement)")
        w("")
        w(f"{defect['assumption']}")
        w("")
        w(f"- From: {_clean(defect['from'])}.")
        w(f"- Precision {defect['precision'][0]:.2f} ({defect['precision'][1]:.2f} to {defect['precision'][2]:.2f}), "
          f"recall {defect['recall'][0]:.2f} ({defect['recall'][1]:.2f} to {defect['recall'][2]:.2f}).")
        w(f"- Result: about **{f1k(defect['rate'])} defects per 1,000 lane PRs** ({conf}% simulation interval "
          f"{f1k(defect['lo'])} to {f1k(defect['hi'])}), with the uncertainty in the rate, the precision and the "
          "recall carried through.")
        w("")

    # ---------------------------------------------------------------- lane vs control
    w("## Lane vs reviewed control")
    w("")
    if control is None:
        w("No reviewed-control stream was supplied, so no comparison is shown.")
    else:
        c = control
        d = c["difference"]
        w(f"Label rates over all PRs in each group (not the audited holdout), in {_clean(c['units'])}:")
        w("")
        w(f"| Group | PRs | Labelled failures | Per 1,000 | {conf}% interval |")
        w("|---|---|---|---|---|")
        for g in ("lane", "control"):
            v = c[g]
            w(f"| {'AI-approval lane' if g == 'lane' else 'Human-reviewed control'} | {v['n']:,} | {v['x']} | "
              f"{f1k(v['rate'])} | {f1k(v['ci'][0])} to {f1k(v['ci'][1])} |")
        if d["rate"] is not None:
            w("")
            w(f"Difference (lane minus control): {f1k(d['rate'])} per 1,000 ({conf}% interval {f1k(d['lo'])} to "
              f"{f1k(d['hi'])}, {d['method']}). The groups are not randomised, and a label that depends on someone "
              "noticing may fire less often where no human looked, so this is a description, not a causal effect.")
    w("")

    # ---------------------------------------------------------------- by approver
    if approvers:
        w("## Escapes by approver inside the holdout")
        w("")
        w("Counts inside the audited holdout only. A PR approved by two accounts counts for both. Small samples; no "
          "correction for comparing many accounts.")
        w("")
        for o, lst in approvers.items():
            w(f"`{o}`:")
            w("")
            w(f"| Approver account | AI reviewer | Audited PRs | Escapes | Per 1,000 | {conf}% interval |")
            w("|---|---|---|---|---|---|")
            for a in lst[:15]:
                ai = "n/a" if a["ai_reviewer"] is None else ("yes" if a["ai_reviewer"] else "no")
                w(f"| {_clean(a['approver'])} | {ai} | {a['audited']} | {a['escapes']} | {f1k(a['rate'])} | "
                  f"{f1k(a['lo'])} to {f1k(a['hi'])} |")
            if len(lst) > 15:
                w(f"| ({len(lst) - 15} more accounts) | | | | | |")
            w("")

    # ---------------------------------------------------------------- ledger
    if ledger is not None:
        w("## Approval ledger")
        w("")
        m = ledger["merges"]
        n = ledger["merged_prs"]
        w(f"Over {ledger['prs']:,} PRs ({n:,} merged), from review states only:")
        w("")
        w("| Merged PRs by approval | PRs | Share of merged |")
        w("|---|---|---|")
        names = {"human_approved": "At least one human approval", "ai_only_approved": "AI approval, no human approval",
                 "ai_reviewed_no_approval": "AI review, no approval at all", "no_review": "No review recorded"}
        for k, lab in names.items():
            w(f"| {lab} | {m[k]:,} | {pct(m[k] / n if n else None)} |")
        w("")
        top = [a for a in ledger["accounts"] if a["kind"] == "ai_reviewer"][:8]
        if top:
            w("| AI reviewer account | PRs reviewed | Approvals | Changes requested | Sole approver of a merge |")
            w("|---|---|---|---|---|")
            for a in top:
                w(f"| {_clean(a['account'])} | {a['prs_reviewed']:,} | {a['approvals']:,} | {a['changes_requested']:,} | "
                  f"{a['sole_approver_merges']:,} |")
            w("")
        w(f"_{_clean(ledger['note'])}_")
        w("")

    # ---------------------------------------------------------------- label quality
    w("## Label quality")
    w("")
    w(f"- The failure label is noisy. Against 400 blind-annotated agent PRs, the research label it follows had precision "
      f"{precision[0]:.2f} ({precision[1]:.2f} to {precision[2]:.2f}) and recall {recall[0]:.2f} ({recall[1]:.2f} to "
      f"{recall[2]:.2f}): roughly 4 in 10 flags are not defects, and about 7 in 10 defects are never flagged. "
      "Rates in label units are therefore not defect rates.")
    w("- The metadata label (30-day revert, fix-forward, red main) has not been validated on its own; it misses any "
      "failure nobody reverted or fixed within 30 days, and any fix that does not reference the PR.")
    if incomplete_labels:
        w(f"- {incomplete_labels:,} lane PRs merged less than 30 days before the labels were taken; their labels can "
          "still change, so recent rates may rise.")
    w("")

    # ---------------------------------------------------------------- drift
    w("## Drift")
    w("")
    any_drift = False
    for e in estimates:
        dr = drift_check(e)
        if dr is None:
            continue
        any_drift = True
        xl, nl = dr["latest"]
        x0, n0 = dr["earlier"]
        verdict = ("higher than the earlier periods: investigate before reading the overall rate as current"
                   if dr["flag"] else "not distinguishable from the earlier periods at this sample size")
        w(f"- `{e['outcome']}`: latest period {_clean(dr['latest_period'])} {xl}/{nl} audited vs {x0}/{n0} before; "
          f"difference {f1k(dr['difference'])} per 1,000 ({conf}% interval {f1k(dr['lo'])} to {f1k(dr['hi'])}): "
          f"{verdict}.")
    if not any_drift:
        w("- One period only; no drift comparison yet.")
    w("- A pooled rate averages over time. A sudden change in an agent, a reviewer or a repository can raise escapes "
      "inside a period before the holdout has enough audits to show it.")
    w("")

    # ---------------------------------------------------------------- verification
    w("## Verify the holdout")
    w("")
    w("Each PR `owner/repo#N` is designated iff HMAC-SHA256(seed, `owner/repo#N`) / 2^256 < its share. The seed's "
      "SHA-256 is published before the period begins and the seed is revealed after it ends.")
    w("")
    if schedule is not None and getattr(schedule, "periods", None):
        w("| Period | Share | Cap | Published commitment sha256(seed) |")
        w("|---|---|---|---|")
        for p in schedule.periods:
            w(f"| {_clean(p.id)} | {pct(p.share)} | {p.cap if p.cap is not None else 'none'} | `{p.commitment}` |")
        pr_ = schedule.probation
        w("")
        if pr_.k > 0:
            w(f"Probation: the first {pr_.k} lane PRs of each new {' / '.join(pr_.by)} are audited at "
              f"{pct(max(pr_.share, 0))} or the period share, whichever is higher.")
        else:
            w("Probation: off.")
        w("")
    w(f"Seeds revealed: {'yes' if seeds_revealed else 'not yet'}. To re-derive every designation: "
      "`python -m mainprise designate --schedule schedule.json --seeds seeds.json --verify designations.jsonl`.")
    w("")

    # ---------------------------------------------------------------- limits
    w("## What this report cannot claim")
    w("")
    for s in [
        "It does not say the lane is safe, approved, or within any budget. It measures what the lane let through, in "
        "the units stated, with intervals.",
        "It counts only escapes that the audit or the label caught. Failures that neither caught are not in any number "
        "here, and label recall is low.",
        "Defect-unit figures rest on an assumption: that the label's precision and recall, measured elsewhere, hold for "
        "this lane.",
        "It does not compare approvers or agents causally. Lane and control PRs differ in more than their review, and "
        "per-approver counts are small.",
        "It does not judge any individual PR or person. Designation is random and says nothing about the PR.",
        "Mainprise never approved, blocked or merged anything here, and read no code or comment bodies; only PR "
        "titles, references, review states, timestamps and CI states.",
    ]:
        w(f"- {s}")
    if notes:
        for s in notes:
            w(f"- {_clean(s)}")
    w("")
    return _guard("\n".join(L))
