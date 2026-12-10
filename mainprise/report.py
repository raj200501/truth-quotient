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
from .holdout import _FIELDS as _DESIGNATION_FIELDS
from .labels import LABEL_PRECISION, LABEL_RECALL, NO_DEFECT_CONVERSION, STUDY_E_COMMENT_LABEL, label_units

_BANNED = re.compile(r"certif", re.I)
# claims a measurement report must not make in user-supplied text (lane names, banners, notes): whole words redacted
_CLAIMS = re.compile(r"\b\w*certif\w*\b|\bguarant\w*\b|\bsafe(?:ty|ly)?\b|\bwithin\s+(?:the\s+|its\s+|any\s+|a\s+)?budget\b",
                     re.I)


def _clean(s) -> str:
    """User-supplied text (names, banners, notes) with certification, guarantee, safety and within-budget claims
    redacted as whole words. The rest of that text is the user's responsibility."""
    return _CLAIMS.sub("[term not used]", str(s)) if s is not None else ""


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


# fields of a designation row that only the (verified) designation file may set; an audit record that carries one is
# refused, so the unverified audits file cannot undo the random selection
PROTECTED = set(_DESIGNATION_FIELDS) | {"key", "agent", "repo_id", "capped"}


def merge_rows(designations: list[dict], labels: list[dict] | None = None, audits: list[dict] | None = None) -> list[dict]:
    """Join designation rows with label rows and audit records on the PR key. An audit record's outcome fields (e.g.
    `audit_fail`, or a stand-in verdict column) are copied; a record that sets a designation field (designated, share,
    inclusion probability, stratum, period, ...) is refused with ValueError. Audit records for PRs that were not
    designated are not copied: only designated PRs are in the holdout (see `stray_audits`)."""
    lab = {r["key"]: r for r in (labels or [])}
    aud = {}
    for A in audits or []:
        bad = sorted(set(A) & PROTECTED - {"key"})
        if bad:
            raise ValueError(f"audit record for {A.get('key')} sets designation field(s) {', '.join(bad)}: the audits "
                             "file may carry outcomes only (key, audited and outcome columns)")
        aud[A["key"]] = A
    out = []
    for d in designations:
        r = dict(d)
        if d["key"] in lab:
            L = lab[d["key"]]
            for k in ("fail", "fail_other", "fail_third", "revert_30d", "fixforward_30d", "red_main", "label_complete"):
                if k in L:
                    r[k] = L[k]
        if d["key"] in aud and d.get("designated"):
            A = aud[d["key"]]
            r["audited"] = bool(A.get("audited", True))
            for k, v in A.items():
                if k not in ("key", "audited"):
                    r[k] = v
        elif audits is not None and d.get("designated"):
            r["audited"] = False          # designated, but no audit record yet
        out.append(r)
    return out


def stray_audits(designations: list[dict], audits: list[dict] | None) -> int:
    """Audit records whose PR is not designated in the designation file (or not in it at all). They are not counted."""
    des = {d["key"] for d in designations if d.get("designated")}
    return sum(1 for A in audits or [] if A.get("key") not in des)


def _near(a, b, tol: float = 0.02) -> bool:
    try:
        return len(a) == len(b) and all(abs(float(x) - float(y)) <= tol for x, y in zip(a, b))
    except (TypeError, ValueError):
        return False


def check_defect_request(outcome: str, validation: dict | None) -> dict:
    """Defect units are opt-in and need precision and recall measured for THAT outcome, with their source.
    - A human audit verdict (`audit_fail`, any `audit*` column) is the reference standard: never converted.
    - Every other outcome needs `validation` = {"precision": (point, lo, hi), "recall": (point, lo, hi), "source": str,
      "unit": str, optional "name" and "rho"} measured for that outcome. The metadata labels (`fail`, ...) have none
      of their own, so they are refused unless the caller has validated them; Study E's comment-label figures are
      refused for them, because they describe a different label.
    Figures within 0.02 of Study E's, or a source or name that cites Study E, are refused for those labels too. If the
    file names the outcome it was measured for (`outcome`), it must be this one. Returns the validation dict."""
    if outcome.startswith("audit"):
        raise ValueError(f"no defect-unit conversion for `{outcome}`: {NO_DEFECT_CONVERSION['audit_fail']}")
    need = ("precision", "recall", "source", "unit")
    if not validation or not all(validation.get(k) for k in need):
        why = NO_DEFECT_CONVERSION.get(outcome, "no precision / recall was supplied for it")
        raise ValueError(f"no defect-unit conversion for `{outcome}`: {why}. Pass that outcome's own precision and "
                         "recall (point, lo, hi), the source of those figures and the defect unit they count")
    named = validation.get("outcome")
    if named is not None and str(named) != outcome:
        raise ValueError(f"the validation file was measured for `{named}`, not for `{outcome}`")
    if outcome in NO_DEFECT_CONVERSION and (
            _near(validation["precision"], STUDY_E_COMMENT_LABEL["precision"])
            or _near(validation["recall"], STUDY_E_COMMENT_LABEL["recall"])
            or re.search(r"study\s*e\b", str(validation.get("source", "")) + " " + str(validation.get("name", "")),
                         re.I)):
        raise ValueError(f"no defect-unit conversion for `{outcome}` with Study E's comment-label figures (or figures "
                         "within 0.02 of them): they were measured for a different label")
    for k in ("precision", "recall"):
        v = tuple(float(x) for x in validation[k])
        if len(v) != 3 or not 0 < v[1] <= v[0] <= v[2] < 1:
            raise ValueError(f"{k} must be (point, lo, hi) with 0 < lo <= point <= hi < 1, got {validation[k]}")
    if not isinstance(validation["source"], str) or not validation["source"].strip():
        raise ValueError("the source of the precision and recall must be a non-empty string")
    return validation


def default_verify_command(schedule_path="schedule.json", designations_path="designations.jsonl",
                           seeds_path="seeds.json", published_path="published.json",
                           prs_path="verifier_prs.jsonl") -> str:
    """The verification command printed in the report. It needs no --lane-rule: `designate --verify` takes the lane
    rule and the AI reviewer list from the schedule, where they are committed."""
    return (f"python -m mainprise designate --schedule {schedule_path} --seeds {seeds_path} --verify {designations_path} "
            f"--prs {prs_path} --published {published_path}")


def build(designations, labels=None, audits=None, *, outcomes=("fail",), units=None, lane_name="AI-approval lane",
          schedule=None, seeds_revealed=False, as_of=None, banner=None, approvers=None, ai_reviewers=None,
          bot_accounts=None, ledger=None, control_rows=None, control_outcome="fail", defect_for=None,
          defect_validation=None, notes=None, alpha=ALPHA, verify_command=None) -> str:
    """Compute every estimate and render the Running Fix. Defect units are off unless `defect_for` names an outcome
    and `defect_validation` gives that outcome's own precision and recall (see `check_defect_request`)."""
    rows = merge_rows(designations, labels, audits)
    stray = stray_audits(designations, audits)
    red_computed = any(L.get("red_main") is not None for L in (labels or []))
    commits_seen = all(L.get("main_commits_seen") is not False for L in (labels or []))
    units = dict(label_units(red_computed, commits_seen), **(units or {}))
    ests = [escape_rate(rows, o, units.get(o, o), alpha) for o in outcomes]
    defect = None
    if defect_for is not None:
        v = check_defect_request(defect_for, defect_validation)
        e = next((e for e in ests if e["outcome"] == defect_for), None)
        if e is None:
            raise ValueError(f"defect units requested for `{defect_for}`, which is not among the outcomes")
        o = e["overall"]
        if o["audited"] > 0:
            kw = dict(rho=float(v.get("rho", 0.0)), alpha=alpha, unit=v["unit"], source=v["source"])
            if o["method"].startswith("Clopper"):
                defect = defect_units(o["escapes"], o["audited"], v["precision"], v["recall"], **kw)
            else:
                defect = defect_units(o["escapes"], o["audited"], v["precision"], v["recall"], rate=o["rate"],
                                      ff_weights=o["ff_weights"], ff_counts=o["ff_counts"], **kw)
            defect["from"] = e["units"]
            defect["label_name"] = v.get("name", defect_for)
    control = None
    if control_rows is not None:
        lane_lab = [r for r in rows if r.get(control_outcome) is not None]
        control = lane_vs_control(lane_lab, control_rows, control_outcome, alpha,
                                  units.get(control_outcome, control_outcome))
    appr = None
    if approvers is not None:
        appr = {o: per_approver(rows, approvers, o, alpha, ai_reviewers, bot_accounts=bot_accounts) for o in outcomes}
    incomplete = sum(1 for r in rows if r.get("label_complete") is False)
    for e in ests:                     # label outcomes exist for every lane PR: give the lane-wide rate as context
        if e["outcome"].startswith("audit"):
            continue
        v = [bool(r[e["outcome"]]) for r in rows if r.get(e["outcome"]) is not None]
        if v and len(v) == len(rows):     # only when the label exists for every lane PR, not just the holdout
            x, n = sum(v), len(v)
            e["lane_wide"] = {"n": n, "x": x, "rate": x / n, "ci": clopper_pearson(x, n, alpha)}
    return render(lane_name=lane_name, estimates=ests, rows=rows, schedule=schedule, seeds_revealed=seeds_revealed,
                  as_of=as_of, banner=banner, defect=defect, control=control, approvers=appr, ledger=ledger,
                  incomplete_labels=incomplete, notes=notes, red_computed=red_computed,
                  verify_command=verify_command, commits_seen=commits_seen, stray_audits=stray)


def render(*, lane_name, estimates, rows, schedule=None, seeds_revealed=False, as_of=None, banner=None, defect=None,
           control=None, approvers=None, ledger=None, incomplete_labels=0, notes=None, red_computed=True,
           verify_command=None, commits_seen=True, stray_audits=0) -> str:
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
        av = e["anytime_valid"]
        scope = "lane" if av["scope"] == "lane" else "audited PRs only, not the lane"
        w(f"| `{e['outcome']}`: {_clean(e['units'])} | {o['lane_prs']:,} | {_shares_text(e['per_period'])} | "
          f"{o['designated']:,} | {o['audited']:,} | {o['escapes']} | **{f1k(o['rate'])}** | "
          f"{f1k(o['lo'])} to {f1k(o['hi'])} ({o['method']}) | {f1k(av['upper'])} ({scope}) |")
    w("")
    for e in estimates:
        o = e["overall"]
        av = e["anytime_valid"]
        if o["audited"] == 0:
            w(f"- `{e['outcome']}`: no designated PR has been audited yet; no rate can be given.")
            continue
        line = (f"- `{e['outcome']}`: the lane admitted {o['lane_prs']:,} PRs. {o['designated']:,} were designated at "
                f"random for a human audit and {o['audited']:,} have an outcome. {o['escapes']} "
                f"{'escape was' if o['escapes'] == 1 else 'escapes were'} found: "
                f"{f1k(o['rate'])} per 1,000 lane PRs ({conf}% interval {f1k(o['lo'])} to {f1k(o['hi'])}), in "
                f"{_clean(e['units'])}.")
        cover = (f" of the {av['covered_prs']:,} lane PRs with a positive holdout share ({av['zero_share_prs']:,} lane "
                 "PRs in periods with share 0 are not covered by it)" if av.get("zero_share_prs") else "")
        if av["upper"] is None:
            line += " No anytime-valid bound is given: no lane PR had a positive holdout share."
        elif av["scope"] == "lane":
            line += (f" Read at any time, the {'rate' + cover if cover else 'lane' + chr(39) + 's rate'} is below "
                     f"{f1k(av['upper'])} per 1,000 with {conf}% "
                     "confidence" + (", assuming a constant failure rate." if av.get("assumes_constant_rate")
                                     else " (weighted bound; it needs no constant-rate assumption)."))
            if av.get("pending") and av.get("pending_counted_as_escapes"):
                line += f" It counts the {av['pending']} designated PRs with no outcome yet as escapes."
            elif av.get("pending"):
                line += (f" This bound leaves out the {av['pending']} designated PRs with no outcome yet; counting "
                         f"them as escapes, it is {f1k(av.get('upper_if_pending_failed'))} per 1,000.")
            if av["upper"] < o["hi"]:
                line += (" (This is below the fixed-time interval's upper end: the two are different procedures, "
                         "a one-sided mixture bound and a two-sided interval, and each holds at its own level.)")
        else:
            line += (f" Among the audited PRs only (not reweighted to the lane), the anytime-valid bound is "
                     f"{f1k(av['upper'])} per 1,000; it is not a bound on the lane's rate, because {av['note']}.")
        w(line)
        if o.get("lane_prs_without_audits"):
            w(f"  - {o['lane_prs_without_audits']:,} of the {o['lane_prs']:,} lane PRs are in periods or strata with "
              "no audited PR. The rate extrapolates the audited strata's rate to them.")
        lw = e.get("lane_wide")
        if lw:
            w(f"  - Across all {lw['n']:,} lane PRs, not only the holdout, the label fired on {lw['x']:,}: "
              f"{f1k(lw['rate'])} per 1,000 ({conf}% interval {f1k(lw['ci'][0])} to {f1k(lw['ci'][1])}). Outside the "
              "holdout nobody audits, so this counts only what production surfaced on its own.")
        if o.get("unaudited_designated"):
            extra = (f", and the anytime-valid bound {f1k(av['upper_if_pending_failed'])} per 1,000"
                     if av.get("upper_if_pending_failed") is not None else "")
            w(f"  - {o['unaudited_designated']} designated PRs have no audit outcome yet. If every one of them were an "
              f"escape, the {conf}% interval's upper end would be {f1k(o.get('hi_if_unaudited_failed'))} per 1,000 "
              f"lane PRs{extra}.")
    if stray_audits:
        w(f"- {stray_audits:,} audit records are for PRs that were not designated (or are not in the designation file). "
          "They are not counted: only designated PRs are in the holdout.")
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
    seen_methods = set()
    for e in estimates:
        av = e["anytime_valid"]
        if (av["method"], av["scope"]) in seen_methods or av["upper"] is None:
            continue
        seen_methods.add((av["method"], av["scope"]))
        prior = (f", prior Beta({av['prior_beta'][0]:g}, {av['prior_beta'][1]:g})" if av.get("prior_beta") else "")
        const = (" It assumes a constant failure rate over the stream." if av.get("assumes_constant_rate", True)
                 else "")
        w(f"The anytime-valid bound is a {av['method']}{prior}. It holds simultaneously at every audit, so the report "
          f"may be read after every PR without inflating the error.{const} Scope: "
          f"{'the lane' if av['scope'] == 'lane' else 'the audited PRs only'}; {av['note']}.")
        w("")

    # ---------------------------------------------------------------- defect units
    if defect is not None:
        w("## In defect units (an assumption, not a measurement)")
        w("")
        w(f"{defect['assumption']}")
        w("")
        w(f"- From: {_clean(defect['from'])}.")
        w(f"- Defect unit: {_clean(defect['unit'])}.")
        w(f"- Precision and recall were measured for {_clean(defect['label_name'])}: precision "
          f"{defect['precision'][0]:.2f} ({defect['precision'][1]:.2f} to {defect['precision'][2]:.2f}), recall "
          f"{defect['recall'][0]:.2f} ({defect['recall'][1]:.2f} to {defect['recall'][2]:.2f}), drawn jointly "
          f"(correlation {defect['rho']:.2f}). Source: {_clean(defect['source'])}.")
        if defect["rate"] is None:
            w(f"- Result: no escape was found, so only an interval is given: **0.0 to {f1k(defect['hi'])} "
              f"{_clean(defect['unit'])} per 1,000 lane PRs** ({conf}% simulation interval).")
        else:
            w(f"- Result: about **{f1k(defect['rate'])} per 1,000 lane PRs** in {_clean(defect['unit'])} ({conf}% "
              f"simulation interval {f1k(defect['lo'])} to {f1k(defect['hi'])}), with the uncertainty in the rate, "
              "the precision and the recall carried through.")
        w("")

    # ---------------------------------------------------------------- lane vs control
    w("## Lane vs reviewed control")
    w("")
    if control is None:
        w("No reviewed-control stream was supplied, so no comparison is shown.")
    else:
        c = control
        d = c["difference"]
        w(f"Outcome compared: `{c['outcome']}`. Label rates over all PRs in each group (not the audited holdout), in "
          f"{_clean(c['units'])}:")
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
        w("Counts inside the audited holdout only. Rates here are per 1,000 audited PRs, not reweighted to the lane, so "
          "they are not comparable with the headline's per-1,000-lane-PR rate when shares differ. A PR approved by two "
          "accounts counts for both. Human approvers are pooled; bots are never pooled with humans. Small samples; no "
          "correction for comparing many accounts.")
        w("")
        kinds = {"ai": "AI reviewer", "unlisted_bot": "bot, not on AI list", "human": "human (pooled)", None: "n/a"}
        for o, lst in approvers.items():
            w(f"`{o}`:")
            w("")
            w(f"| Approver account | Kind | Audited PRs | Escapes | Per 1,000 audited PRs (not reweighted) | "
              f"{conf}% interval |")
            w("|---|---|---|---|---|---|")
            for a in lst[:15]:
                w(f"| {_clean(a['approver'])} | {kinds.get(a.get('kind'), 'n/a')} | {a['audited']} | {a['escapes']} | "
                  f"{f1k(a['rate'])} | {f1k(a['lo'])} to {f1k(a['hi'])} |")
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
                 "unlisted_bot_approved": "Bot approval, bot not on AI list (no human or listed AI approval)",
                 "ai_reviewed_no_approval": "AI review, no approval at all",
                 "unlisted_bot_reviewed_no_approval": "Review by a bot not on AI list, no approval",
                 "no_review": "No review by any account"}
        for k, lab in names.items():
            if k in m:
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
        ub = ledger.get("unlisted_bot_approvers") or {}
        if ub:
            w("**Bots not on the AI reviewer list approved merges.** Classify them (add AI reviewers to the list), or "
              "the lane rule and the ledger will not count their approvals as AI approvals: "
              + ", ".join(f"{_clean(k)} ({v:,})" for k, v in list(ub.items())[:10]) + ".")
            w("")
        w(f"_{_clean(ledger['note'])}_")
        w("")

    # ---------------------------------------------------------------- label quality
    pr_, rc_ = LABEL_PRECISION, LABEL_RECALL
    w("## Label quality")
    w("")
    w("- Mainprise's metadata label (30-day revert, fix-forward"
      + (", red main" if red_computed else "; red main not computed here")
      + ("" if commits_seen else "; no main-branch commits supplied, so reverts pushed straight to main are not seen")
      + ") has not been validated on its own. It misses any failure nobody reverted or fixed within 30 days, and any "
      "fix that does not reference the PR. Rates in label units are not defect rates.")
    w(f"- The closest measured label is a different one: {STUDY_E_COMMENT_LABEL['name']}. Against 400 closed agent "
      f"PRs with human feedback, annotated blind by one AI annotator without human adjudication, it had precision "
      f"{pr_[0]:.2f} ({pr_[1]:.2f} to {pr_[2]:.2f}) and recall {rc_[0]:.2f} ({rc_[1]:.2f} to {rc_[2]:.2f}): roughly "
      "4 in 10 of its flags were not defects, and about 7 in 10 defects were never flagged. By agent, the conversion "
      "ratio (precision / recall) ran from 1.3 to 3.5. Those figures describe that comment label, not this one.")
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
          f"difference {f1k(dr['difference'])} per 1,000 audited PRs, not reweighted to the lane ({conf}% interval "
          f"{f1k(dr['lo'])} to {f1k(dr['hi'])}): {verdict}.")
    if not any_drift:
        w("- One period only; no drift comparison yet.")
    w("- A pooled rate averages over time. A sudden change in an agent, a reviewer or a repository can raise escapes "
      "inside a period before the holdout has enough audits to show it.")
    w("")

    # ---------------------------------------------------------------- verification
    w("## Verify the holdout")
    w("")
    w("Each PR `owner/repo#N` is designated iff HMAC-SHA256(key, `owner/repo#N`) / 2^256 < its share, where the key is "
      "the period's 32-byte seed (or, if the period names a public beacon round, HMAC-SHA256(seed, the beacon value)). "
      "Before the period begins, the seed's SHA-256 and the period's configuration hash (share, cap, dates, probation "
      "rule, lane rule and AI reviewer list, beacon round) are published; the seed is revealed after it ends. The "
      "verifier re-derives every row from the schedule and the seed and compares it field by field.")
    w("")
    if schedule is not None and getattr(schedule, "periods", None):
        w("| Period | Share | Cap | Beacon round | Seed commitment sha256(seed) | Configuration hash | Lane PRs |")
        w("|---|---|---|---|---|---|---|")
        for p in schedule.periods:
            nl = sum(1 for r in rows if r["period"] == p.id)
            w(f"| {_clean(p.id)} | {pct(p.share)} | {p.cap if p.cap is not None else 'none'} | "
              f"{_clean(p.beacon) if p.beacon else 'none'} | `{p.commitment}` | "
              f"{'`' + p.config_hash + '`' if p.config_hash else 'not committed'} | {nl:,} |")
        pb = schedule.probation
        w("")
        ld = getattr(schedule, "lane", None)
        if ld is not None and ld.rule is not None:
            names = ", ".join(_clean(x) for x in ld.ai_reviewers[:10]) + (
                f" and {len(ld.ai_reviewers) - 10} more" if len(ld.ai_reviewers) > 10 else "")
            w(f"Lane definition (committed in every configuration hash): rule `{ld.rule}`, with "
              f"{len(ld.ai_reviewers)} AI reviewer accounts (sha256 of the sorted list `{ld.ai_sha256()}`): {names}.")
        else:
            w("Lane definition: no lane rule is committed in the schedule. The lane is every merged PR in the PR list "
              "(or its `lane` field), so which PRs belong to the lane was not fixed before the period.")
        w("")
        if pb.k > 0:
            est = "; ".join(f"{k}: {', '.join(sorted(v))}" for k, v in pb.established.items() if v) or "none"
            w(f"Probation: the first {pb.k} lane PRs of each new {' / '.join(pb.by)} are audited at "
              f"{pct(max(pb.share, 0))} or the period share, whichever is higher. Established (not new): {est}.")
        else:
            w("Probation: off.")
        if any(not p.beacon for p in schedule.periods):
            w("")
            w("Periods without a beacon round: whoever holds the seed knows every designation in advance. If that is "
              "the audited organisation, it could steer PRs away from the audit (for example by delaying a merge into "
              "the next period). Commit-reveal stops choosing after the fact, not advance knowledge.")
        w("")
    w(f"Seeds revealed: {'yes' if seeds_revealed else 'not yet'}. To re-derive every designation: "
      f"`{verify_command or default_verify_command()}`. Here the `--prs` file is the verifier's own list of the "
      "lane's PRs, enumerated independently (for example from GitHub with `python -m mainprise.github`); seeds.json "
      "holds the revealed seeds and published.json the configuration hashes published before each period. Without an "
      "independent `--prs`, lane membership and merge times are as reported by the organisation, and omitted PRs "
      "cannot be detected.")
    w("")

    # ---------------------------------------------------------------- limits
    w("## What this report cannot claim")
    w("")
    for s_ in [
        "It does not say the lane is acceptable or meets any budget. It measures what the lane let through, in the "
        "units stated, with intervals.",
        "It counts only escapes that the audit or the label caught. Failures that neither caught are not in any number "
        "here, and label recall is low.",
        "Any defect-unit figure rests on an assumption: that precision and recall measured for that label on another "
        "sample hold for this lane.",
        "It does not compare approvers or agents causally. Lane and control PRs differ in more than their review, and "
        "per-approver counts are small.",
        "It does not judge any individual PR or person. Designation is random and says nothing about the PR.",
        "Lane membership is self-reported unless it was checked against the platform.",
        "Mainprise never approved, blocked or merged anything here, and kept no code or comment bodies. It kept PR "
        "titles, the first line of main-branch commit messages, PR references and commit SHAs, review states, "
        "account logins, repository ids, timestamps, and CI status and check-run names and states. Its fetcher "
        "downloads PR bodies and commit messages, extracts PR references and SHAs, and drops the rest of the text.",
    ]:
        w(f"- {s_}")
    if notes:
        for s_ in notes:
            w(f"- {_clean(s_)}")
    w("")
    return _guard("\n".join(L))
