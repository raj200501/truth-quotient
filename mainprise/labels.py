"""The in-perimeter outcome label, from PR metadata only.

A merged PR is labelled a failure (`fail`) if, within `window_days` (default 30) after it merged:
  - revert_30d      a revert names it: a revert PR or main-branch commit (title starts with Revert / Rollback / Back out)
                    that references the PR (owner/repo#N, #N, PR URL), its merge commit or one of its commits (SHA
                    prefix of 7 or more), or whose title is GitHub's `Revert "<the PR's title>"`;
  - fixforward_30d  a fix-forward names it: a later PR (or main commit) whose title says fix / fixes / hotfix / bugfix
                    and that references the PR or its commits;
                    backports and cherry-picks ("[release/x] ...", "backport", "cherry-pick") are never evidence;
  - red_main        main went red on its merge commit: when CI statuses are supplied, the latest state of any status
                    context on the merge commit is failure or error. None when no statuses are supplied.

Inputs are titles, references, SHAs, authors and timestamps. Bodies are never read here: callers (github.py, the demo)
extract references from a body with `_util.extract_refs` and drop the body.

Authorship tiers are analogous to Study E's clean_label.py tiers (fail_any / fail_other / fail_third), not the same:
  fail (= fail_any)  any evidence;
  fail_other         excludes evidence written by the PR's own author account;
  fail_third         also excludes evidence written by a coding-agent account (the operator-agent loop). Study E's
                     third tier instead excludes comments that address a coding agent; Mainprise has no comment text,
                     so it uses the evidence author's account. Red main is a platform signal and counts in every tier.
Labels for PRs merged less than `window_days` before `as_of` are incomplete (`label_complete` false).

Noise: this metadata label has NOT been validated. The closest measured label is a different one: Study E's
comment-based failure-report label (a failure reported in review comments by any non-bot account). Against 400 closed
agent PRs with human feedback, annotated by one AI annotator without human adjudication, it had precision 0.59
(0.52-0.67) and recall 0.31 (0.24-0.40); by agent the conversion ratio (precision / recall) ran from 1.3 to 3.5 (E14). Those
figures describe that comment label only. Expect the metadata label to miss failures nobody reverted or fixed within
the window, and fixes that do not reference the PR.
"""
from __future__ import annotations

import re
from collections import defaultdict

from ._util import DAY, iso, pr_key, to_ts

WINDOW_DAYS = 30
# Validation of Study E's comment-based failure-report label (NOT of this module's metadata label), as RESULTS.md E14
# X2 reports it: research/studies/E_agent_prs_in_the_wild/results/redteam_checks.json, key X2.precision_recall.fail,
# point and 95% stratified-bootstrap interval (the same points as annotation_validation.json, whose plain bootstrap
# gives a slightly wider recall interval). RHO is the normal-score correlation of precision and recall across a joint
# bootstrap of the same 400 annotated PRs (they share the true positives).
STUDY_E_COMMENT_LABEL = {
    "name": "Study E's comment-based failure-report label (a failure reported in review comments by any non-bot "
            "account; Study E fail_any)",
    "precision": (0.5932, 0.5177, 0.6663),
    "recall": (0.3053, 0.2384, 0.4009),
    "rho": 0.30,
    "unit": "reported defects of any kind, as judged by the research annotator",
    "source": ("400 closed agent PRs with human feedback (AIDev), stratified, annotated blind by one AI annotator "
               "without human adjudication; by agent the conversion ratio (precision / recall) runs from 1.3 to 3.5 (E14)"),
}
LABEL_PRECISION = STUDY_E_COMMENT_LABEL["precision"]   # kept for the label-quality caveat
LABEL_RECALL = STUDY_E_COMMENT_LABEL["recall"]
# outcomes that must not be converted to defect units: the metadata labels have no validation of their own, and a
# real human audit is the reference standard, not a noisy proxy
NO_DEFECT_CONVERSION = {
    "fail": "the metadata label has no precision / recall of its own",
    "fail_other": "the metadata label has no precision / recall of its own",
    "fail_third": "the metadata label has no precision / recall of its own",
    "revert_30d": "the metadata label has no precision / recall of its own",
    "fixforward_30d": "the metadata label has no precision / recall of its own",
    "red_main": "the metadata label has no precision / recall of its own",
    "audit_fail": "a human audit verdict is the reference standard, not a noisy proxy to be corrected",
}

REVERT_TITLE = re.compile(r"^\s*(?:\[[^\]]{0,40}\]\s*)?(?:revert(?:s|ing|ed)?|roll(?:ing)?[ -]?back|back(?:ing)?[ -]?out)\b", re.I)
FIX_TITLE = re.compile(r"\b(?:fix(?:es|ed|ing|up)?|hot-?fix(?:es)?|bug-?fix(?:es)?|bug fix)\b", re.I)
GH_REVERT = re.compile(r'^\s*Revert\s+"(.*)"\s*$', re.S)
# backports and cherry-picks copy a PR to another branch; they are not evidence that it failed
BACKPORT = re.compile(r"^\s*\[(?:release|backport|hotfix/|v?\d)[^\]]*\]|\bback-?port(?:ed|ing)?\b|\bcherry[- ]?pick", re.I)
# coding-agent accounts and branch prefixes (examples; configurable)
AGENT_ACCOUNT = re.compile(r"^(copilot|copilot-swe-agent|devin-ai-integration|google-labs-jules|chatgpt-codex-connector|"
                           r"claude|cursor|openhands-agent|sweep-ai|codegen-sh)(\[bot\])?$", re.I)


def _ts(x):
    return to_ts(x)


def _shas(pr: dict) -> list[str]:
    out = []
    for s in [pr.get("merge_commit_sha")] + list(pr.get("commit_shas") or []):
        if s and len(s) >= 7:
            out.append(s.lower())
    return out


def _evidence_items(prs: list[dict], commits: list[dict]) -> list[dict]:
    """Every later PR or main commit that could revert or fix-forward another PR."""
    items = []
    for p in prs:
        title = p.get("title") or ""
        if BACKPORT.search(title):
            continue
        is_rev = bool(REVERT_TITLE.search(title))
        is_fix = (not is_rev) and bool(FIX_TITLE.search(title))
        if not (is_rev or is_fix):
            continue
        repo = p["repo"].lower()
        items.append({"kind": "pr", "id": pr_key(repo, p["number"]), "repo": repo, "title": title,
                      "author": (p.get("author") or "").lower(), "agent": p.get("agent"),
                      "at": _ts(p.get("created_at")), "merged": p.get("merged_at") not in (None, ""),
                      "merged_known": "merged_at" in p, "refs": list(p.get("refs") or []),
                      "type": "revert" if is_rev else "fixforward"})
    for c in commits:
        title = (c.get("title") or "").split("\n", 1)[0]
        if BACKPORT.search(title):
            continue
        is_rev = bool(REVERT_TITLE.search(title))
        is_fix = (not is_rev) and bool(FIX_TITLE.search(title))
        if not (is_rev or is_fix):
            continue
        repo = c["repo"].lower()
        items.append({"kind": "commit", "id": "sha:" + c["sha"].lower(), "repo": repo, "title": title,
                      "author": (c.get("author") or "").lower(), "agent": None, "at": _ts(c.get("date")),
                      "merged": True, "merged_known": True, "refs": list(c.get("refs") or []),
                      "type": "revert" if is_rev else "fixforward"})
    return items


def _tier(ev: dict, target_author: str, agent_account=AGENT_ACCOUNT) -> str:
    if ev["author"] and ev["author"] == target_author:
        return "self"
    if ev.get("agent") or (ev["author"] and agent_account.match(ev["author"])):
        return "agent"
    return "third"


def red_main_states(statuses: list[dict]) -> dict[str, bool]:
    """sha -> True if the latest state of any CI context on that commit is failure/error, False if all latest are
    success, absent if only pending/unknown."""
    latest: dict[tuple, tuple] = {}
    for s in statuses:
        sha = (s.get("sha") or "").lower()
        ctx = s.get("context") or "default"
        t = _ts(s.get("created_at")) or 0.0
        k = (sha, ctx)
        if k not in latest or t >= latest[k][0]:
            latest[k] = (t, (s.get("state") or "").lower())
    out: dict[str, bool] = {}
    by_sha = defaultdict(list)
    for (sha, _), (_, st) in latest.items():
        by_sha[sha].append(st)
    for sha, sts in by_sha.items():
        if any(x in ("failure", "error", "failed", "timed_out", "cancelled_failure") for x in sts):
            out[sha] = True
        elif all(x in ("success", "neutral", "skipped") for x in sts):
            out[sha] = False
    return out


def label_prs(prs: list[dict], commits: list[dict] | None = None, statuses: list[dict] | None = None,
              as_of=None, window_days: float = WINDOW_DAYS, require_merged: bool = True,
              agent_account=AGENT_ACCOUNT) -> list[dict]:
    """Label every merged PR in `prs`. `prs` should hold all PRs of the repositories (not only lane PRs), so that
    reverts and fix-forwards opened by anyone are seen. Returns one row per merged PR."""
    commits = commits or []
    W = window_days * DAY
    as_of_ts = _ts(as_of) if as_of is not None else None
    items = _evidence_items(prs, commits)
    if require_merged:
        items = [e for e in items if e["merged"] or not e["merged_known"]]
    # indexes: by referenced PR key, by 7-char SHA prefix, by reverted title
    by_key = defaultdict(list)
    by_sha7 = defaultdict(list)
    by_title = defaultdict(list)
    for e in items:
        for r in e["refs"]:
            if r.startswith("sha:"):
                by_sha7[r[4:11]].append((e, r[4:]))
            else:
                by_key[r].append(e)
        if e["type"] == "revert":
            m = GH_REVERT.match(e["title"])
            if m:
                by_title[(e["repo"], m.group(1).strip())].append(e)
    red = red_main_states(statuses) if statuses is not None else None

    out = []
    for p in prs:
        m_at = _ts(p.get("merged_at"))
        if m_at is None:
            continue
        repo = p["repo"].lower()
        key = pr_key(repo, p["number"])
        author = (p.get("author") or "").lower()
        shas = _shas(p)
        cands = {}
        for e in by_key.get(key, []):
            cands[id(e)] = (e, key)
        for s in shas:
            for e, h in by_sha7.get(s[:7], []):
                if s.startswith(h) or h.startswith(s):
                    cands[id(e)] = (e, "sha:" + h)
        for e in by_title.get((repo, (p.get("title") or "").strip()), []):
            cands.setdefault(id(e), (e, "title"))
        evidence = []
        for e, via in cands.values():
            if e["id"] == key or (e["kind"] == "commit" and e["id"][4:] in shas):
                continue
            if e["at"] is None or not (m_at < e["at"] <= m_at + W):
                continue
            evidence.append({"type": e["type"], "by": e["id"], "via": via, "author": e["author"],
                             "tier": _tier(e, author, agent_account), "at": iso(e["at"])})
        evidence.sort(key=lambda x: x["at"])
        red_main = None
        if red is not None:
            mc = (p.get("merge_commit_sha") or "").lower()
            red_main = red.get(mc) if mc else None
        rev = any(x["type"] == "revert" for x in evidence)
        ff = any(x["type"] == "fixforward" for x in evidence)
        rm = bool(red_main)
        out.append({
            "key": key, "merged_at": iso(m_at), "author": author, "agent": p.get("agent"),
            "main_commits_seen": bool(commits),
            "label_complete": None if as_of_ts is None else bool(as_of_ts >= m_at + W),
            "revert_30d": rev, "fixforward_30d": ff, "red_main": red_main,
            "fail": rev or ff or rm,
            "fail_other": rm or any(x["tier"] != "self" for x in evidence),
            "fail_third": rm or any(x["tier"] == "third" for x in evidence),
            "evidence": evidence,
        })
    return out


LABEL_UNITS = {
    "fail": "label units: 30-day revert, fix-forward or red main after merge (metadata label, any author)",
    "fail_other": "label units: 30-day revert, fix-forward or red main, excluding evidence by the PR's own author",
    "fail_third": "label units: 30-day revert, fix-forward or red main, by a third party (not the author, not an agent)",
    "audit_fail": "audit units: the human auditor recorded a defect on the audited PR",
}
_NO_RED = {
    "fail": "label units: 30-day revert or fix-forward after merge (metadata label, any author",
    "fail_other": "label units: 30-day revert or fix-forward, excluding evidence by the PR's own author (",
    "fail_third": "label units: 30-day revert or fix-forward, by a third party, not the author or an agent (",
}
_NOTE_RED = "red main not computed: no CI state supplied for any merge commit"
_NOTE_COMMITS = "no main-branch commits supplied: reverts and fixes pushed straight to main not seen"


def label_units(red_main_computed: bool, main_commits_seen: bool = True) -> dict:
    """Units text for each outcome. The metadata label's text names red main only when CI statuses gave a state for
    at least one merge commit, and says so when no main-branch commits were supplied."""
    out = dict(LABEL_UNITS)
    for k in ("fail", "fail_other", "fail_third"):
        notes = ([] if red_main_computed else [_NOTE_RED]) + ([] if main_commits_seen else [_NOTE_COMMITS])
        if not notes:
            continue
        if red_main_computed:
            base = LABEL_UNITS[k]
            out[k] = (base[:-1] + "; " if base.endswith(")") else base + " (") + "; ".join(notes) + ")"
        else:
            base = _NO_RED[k]
            out[k] = base + ("; " if base.endswith("author") else "") + "; ".join(notes) + ")"
    return out
