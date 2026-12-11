"""Approval ledger from PR review metadata: who approved what, and how many merges no human approved.

Reads review states, reviewer accounts and timestamps only (never review bodies). The list of AI reviewer accounts is
configurable; the defaults below are common review bots, given as examples only. An account not on the list that ends
in [bot] (or has user_type Bot) is counted as an unlisted bot: its approvals get their own category ('bot approval,
not on AI list'), never 'no review' and never human, and the ledger lists such accounts so they can be classified.
Everything else counts as a human account.
"""
from __future__ import annotations

from collections import defaultdict

from ._util import pr_key, to_ts

# Examples only: extend or replace with the reviewer accounts your organisation actually runs.
DEFAULT_AI_REVIEWERS = (
    "copilot-pull-request-reviewer[bot]", "coderabbitai[bot]", "gemini-code-assist[bot]", "chatgpt-codex-connector[bot]",
    "cursor[bot]", "greptile-apps[bot]", "sourcery-ai[bot]", "qodo-code-review[bot]", "ellipsis-dev[bot]",
    "cubic-dev-ai[bot]", "graphite-app[bot]", "baz-reviewer[bot]", "claude[bot]", "devin-ai-integration[bot]",
)


def account_kind(user: str, ai_reviewers, user_type: str | None = None) -> str:
    u = (user or "").lower()
    if u in ai_reviewers:
        return "ai_reviewer"
    if u.endswith("[bot]") or (user_type or "").lower() == "bot":
        return "other_bot"
    return "human"


def _reviews_before_merge(pr: dict):
    m = to_ts(pr.get("merged_at"))
    for rv in pr.get("reviews") or []:
        t = to_ts(rv.get("submitted_at"))
        if m is not None and t is not None and t > m:
            continue
        yield rv


def approvers_by_pr(prs: list[dict]) -> dict[str, list[str]]:
    """PR key -> accounts that approved it before it merged (or ever, if unmerged)."""
    out = {}
    for pr in prs:
        names = sorted({(rv.get("user") or "").lower() for rv in _reviews_before_merge(pr)
                        if (rv.get("state") or "").upper() == "APPROVED" and rv.get("user")})
        out[pr_key(pr["repo"], pr["number"])] = names
    return out


MERGE_CLASSES = ("human_approved", "ai_only_approved", "unlisted_bot_approved", "ai_reviewed_no_approval",
                 "unlisted_bot_reviewed_no_approval", "no_review")


def classify_merge(pr: dict, ai_reviewers) -> str | None:
    """For a merged PR, the first that applies: 'human_approved'; 'ai_only_approved' (a listed AI reviewer approved,
    no human did); 'unlisted_bot_approved' (a bot not on the AI list approved, no human or listed AI reviewer did);
    'ai_reviewed_no_approval' (a listed AI reviewer reviewed, nobody approved); 'unlisted_bot_reviewed_no_approval';
    'no_review' (no review by any account). None if not merged."""
    if not pr.get("merged_at"):
        return None
    ai_appr = hu_appr = ai_rev = bot_appr = bot_rev = False
    for rv in _reviews_before_merge(pr):
        k = account_kind(rv.get("user"), ai_reviewers, rv.get("user_type"))
        appr = (rv.get("state") or "").upper() == "APPROVED"
        if k == "human" and appr:
            hu_appr = True
        elif k == "ai_reviewer":
            ai_rev = True
            ai_appr = ai_appr or appr
        elif k == "other_bot":
            bot_rev = True
            bot_appr = bot_appr or appr
    if hu_appr:
        return "human_approved"
    if ai_appr:
        return "ai_only_approved"
    if bot_appr:
        return "unlisted_bot_approved"
    if ai_rev:
        return "ai_reviewed_no_approval"
    if bot_rev:
        return "unlisted_bot_reviewed_no_approval"
    return "no_review"


def bot_accounts(prs: list[dict]) -> set[str]:
    """Reviewer accounts that are bots by name ([bot]) or by user_type."""
    out = set()
    for pr in prs:
        for rv in pr.get("reviews") or []:
            u = (rv.get("user") or "").lower()
            if u and (u.endswith("[bot]") or (rv.get("user_type") or "").lower() == "bot"):
                out.add(u)
    return out


def unlisted_bot_approvers(prs: list[dict], ai_reviewers) -> dict[str, int]:
    """Bot accounts not on the AI reviewer list that approved merged PRs, with the number of such merges."""
    ai = {a.lower() for a in ai_reviewers}
    out = defaultdict(int)
    for pr in prs:
        if not pr.get("merged_at"):
            continue
        for u in {(rv.get("user") or "").lower() for rv in _reviews_before_merge(pr)
                  if (rv.get("state") or "").upper() == "APPROVED"
                  and account_kind(rv.get("user"), ai, rv.get("user_type")) == "other_bot"}:
            out[u] += 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def in_lane(pr: dict, ai_reviewers, rule: str = "ai_only_approved") -> bool:
    """Lane membership inferred from review metadata (use an explicit `lane` field when the org has one).
    rule 'ai_only_approved': merged with an AI approval and no human approval;
    rule 'no_human_approval': merged with an AI review (any state) and no human approval.
    Approvals by bots that are not on the AI list do not count: check `unlisted_bot_approvers` and extend the list."""
    if "lane" in pr and pr["lane"] is not None:
        return bool(pr["lane"])
    c = classify_merge(pr, ai_reviewers)
    if rule == "ai_only_approved":
        return c == "ai_only_approved"
    if rule == "no_human_approval":
        return c in ("ai_only_approved", "ai_reviewed_no_approval")
    raise ValueError(f"unknown lane rule {rule!r}")


HUMAN_POOL = "(human approvers, pooled)"


def _pool_human_accounts(accounts: list[dict], prs: list[dict]) -> list[dict]:
    """Pool event counts; count each PR once even when several humans reviewed it."""
    humans = {a["account"] for a in accounts if a["kind"] == "human"}
    if not humans:
        return accounts
    event_fields = ("reviews", "approvals", "changes_requested", "commented", "sole_approver_merges")
    pooled = {"account": HUMAN_POOL, "kind": "human", "ai_reviewer": False,
              **{k: sum(a[k] for a in accounts if a["account"] in humans) for k in event_fields}}
    pooled["prs_reviewed"] = 0
    pooled["approved_merged_prs"] = 0
    for pr in prs:
        reviews = [rv for rv in _reviews_before_merge(pr)
                   if (rv.get("user") or "").lower() in humans]
        pooled["prs_reviewed"] += bool(reviews)
        pooled["approved_merged_prs"] += bool(pr.get("merged_at")) and any(
            (rv.get("state") or "").upper() == "APPROVED" for rv in reviews)
    # sole_approver_merges still means a merge with exactly one original account approving.
    return [a for a in accounts if a["account"] not in humans] + [pooled]


def build_ledger(prs: list[dict], ai_reviewers=DEFAULT_AI_REVIEWERS, *,
                 include_human_accounts: bool = False) -> dict:
    """Individual bot accounts and a pooled human row, unless explicitly opted in.

    Source PR metadata and approvers_by_pr still contain identities inside the caller's process.
    Pooling this derived ledger is data minimisation, not anonymisation of the input files.
    """
    ai = {a.lower() for a in ai_reviewers}
    acc = defaultdict(lambda: {"kind": None, "prs_reviewed": 0, "reviews": 0, "approvals": 0, "changes_requested": 0,
                               "commented": 0, "approved_merged_prs": 0, "sole_approver_merges": 0})
    merges = defaultdict(int)
    n_prs = n_merged = 0
    for pr in prs:
        n_prs += 1
        merged = bool(pr.get("merged_at"))
        n_merged += merged
        seen = set()
        approvers = set()
        for rv in _reviews_before_merge(pr):
            u = (rv.get("user") or "").lower()
            if not u:
                continue
            a = acc[u]
            a["kind"] = account_kind(u, ai, rv.get("user_type"))
            a["reviews"] += 1
            st = (rv.get("state") or "").upper()
            a["approvals"] += st == "APPROVED"
            a["changes_requested"] += st == "CHANGES_REQUESTED"
            a["commented"] += st == "COMMENTED"
            if st == "APPROVED":
                approvers.add(u)
            if u not in seen:
                a["prs_reviewed"] += 1
                seen.add(u)
        if merged:
            for u in approvers:
                acc[u]["approved_merged_prs"] += 1
            if len(approvers) == 1:
                acc[next(iter(approvers))]["sole_approver_merges"] += 1
            merges[classify_merge(pr, ai)] += 1
    accounts = [{"account": u, **v, "ai_reviewer": v["kind"] == "ai_reviewer"} for u, v in acc.items()]
    if not include_human_accounts:
        accounts = _pool_human_accounts(accounts, prs)
    accounts.sort(key=lambda d: (-d["approvals"], -d["reviews"], d["account"]))
    share = lambda k: merges[k] / n_merged if n_merged else None  # noqa: E731
    return {
        "prs": n_prs, "merged_prs": n_merged,
        "merges": {k: merges[k] for k in MERGE_CLASSES},
        "ai_only_merge_share": share("ai_only_approved"),
        "no_human_approval_merge_share": (merges["ai_only_approved"] + merges["ai_reviewed_no_approval"]) / n_merged
        if n_merged else None,
        "ai_reviewer_accounts": sorted(ai),
        "unlisted_bot_approvers": unlisted_bot_approvers(prs, ai),
        "accounts": accounts,
        "human_account_mode": "individual (explicit opt-in)" if include_human_accounts else "pooled",
        "note": ("AI reviewer list is configurable; defaults are common review bots, given as examples only. Bots that "
                 "approved merges but are not on the list are shown separately: classify them."),
    }
