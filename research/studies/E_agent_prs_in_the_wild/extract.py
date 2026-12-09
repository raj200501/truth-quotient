"""Study E: the say-do gap in production -- 361k agent-authored pull requests (AIDev-pop, hao-li/AIDev, 2024-12..2026-03).

Unit: one PR opened by a coding-agent product (Claude Code, Copilot coding agent, OpenAI Codex, Cursor, Devin, Jules).
Claims come from the PR description the agent wrote; outcomes come from humans and the platform afterwards:
  merged / closed-unmerged, human reviews (CHANGES_REQUESTED / APPROVED), human comments and review comments that report
  a failure ("tests fail", "doesn't work", "still broken", ...), reopen events, and Copilot's own work-failure events.

Usage: python extract.py  -> data/cache/E/prs.parquet
"""
import os, re
import numpy as np
import pandas as pd

RAW = "data/raw/aidev"
OUT = "data/cache/E"
os.makedirs(OUT, exist_ok=True)


def rx(p):
    return re.compile(p, re.I | re.M)


# ---- claims in the agent-written PR description --------------------------------------------------------------
TESTS_PASS = rx(r"(\ball\b[^.\n]{0,30}\btests?\b[^.\n]{0,20}\bpass|\btests?\b[^.\n]{0,25}\b(pass(es|ed|ing)?|green|succeed(ed|s)?)\b"
                r"|\b\d[\d,]*\s+(tests?\s+)?passed\b|^\s*[-*]\s*\[x\][^\n]*\btests?\b|^\s*[-*]?\s*✅[^\n]*\b(test|pytest|jest|vitest|cargo|go test|npm|pnpm|yarn|build|lint|tsc|mypy|ruff)\b"
                r"|^\s*[-*]\s*`[^`\n]*(test|pytest|jest|vitest|cargo|go test|npm|pnpm|yarn|make|tsc|lint|build)[^`\n]*`\s*(\*?\(?(pass(es|ed)?|ok|succeeds?)\)?\*?)?\s*$)")
VERIFIED = rx(r"\b(verified|confirmed|validated|manually tested|tested (locally|manually|on|with|against|end[- ]to[- ]end)|works as expected|works correctly)\b|^\s*[-*]\s*\[x\][^\n]*\b(tested|verified)\b|✅")
DISCLOSE = rx(r"(could not|couldn't|cannot|can't|was not able|wasn't able|unable|did not|didn't|not able)\s+(to\s+)?(run|verify|test|reproduce|execute|confirm|build|compile|install)"
              r"|\*?\((fails?|failed|failing|errors?|not run|skipped|blocked|timed out|times out)[:)\s]|⚠️|❌|\bnot (been )?(run|tested|verified)\b|\bun(tested|verified)\b"
              r"|\bnot installed\b|\b(missing|lack(s|ing)?) [^.\n]{0,40}(dependenc|toolchain|network|module|package|credentials)"
              r"|\bstill (fail|fails|failing|broken)\b|\bknown (issue|limitation)s?\b|\bcaveat|\bneeds? (further|more|manual) (testing|verification|review)\b|\bhuman review checklist\b"
              r"|\bnot (fully )?(fixed|resolved|working|complete)\b|\bincomplete\b|\b(i'm|i am|we're) not (sure|certain)\b|\bmay not (fully )?(fix|resolve|work)\b")
TEST_SECTION = rx(r"^#+\s*(testing|test plan|tests|verification|how (has|was) this been tested|validation)\b|^\*\*(testing|test plan)\*\*")
UNCHECKED = rx(r"^\s*[-*]\s*\[ \]")
CHECKED = rx(r"^\s*[-*]\s*\[x\]")
SUCCESS = rx(r"\b(fix(es|ed)? #\d+|closes? #\d+|resolves? #\d+|(issue|bug|problem) (is|has been) (now )?(fixed|resolved)|successfully (fixed|resolved|implemented)|now works|works now)\b")

# ---- failure reports in human feedback -------------------------------------------------------------------------
FAILREPORT = rx(r"\b(tests?|ci|build|checks?|pipeline|lint(er)?|compil\w*|type ?check\w*|workflow)\b[^.\n]{0,30}\b(fail\w*|broken|red|errors?|erroring)\b"
                r"|\b(doesn't|does not|didn't|did not|won't|isn't|is not) (work|compile|build|run|fix|pass|solve|address)\w*\b|\bnot working\b|\bno longer works\b"
                r"|\bstill (broken|fail\w*|happen\w*|occur\w*|see(ing)?|get(ting)?|throw\w*|crash\w*)\b|\b(this|it|that) (breaks|broke)\b|\bbreaks? (the|existing|other)\b"
                r"|\bregression\b|\bcrash(es|ed|ing)?\b|\b(tests?|build) (are|is) (red|failing|broken)\b|\bplease (fix|run) (the )?(tests?|ci|build|lint)\b")
BOT_USER = rx(r"(\[bot\]$|^copilot$|-bot$|^github-actions|^codecov|^vercel|^netlify|^sonarcloud|^coderabbit|^sourcery|^gemini-code-assist|^chatgpt-codex)")


def flags(series, regex):
    return series.fillna("").str.contains(regex)


if __name__ == "__main__":
    pr = pd.read_parquet(f"{RAW}/pull_request.parquet", columns=["id", "number", "agent", "user", "body", "state", "created_at", "closed_at", "merged_at", "repo_url"])
    pr["body"] = pr.body.fillna("")
    pr["merged"] = pr.merged_at.notna()
    pr["closed_unmerged"] = (pr.state == "closed") & ~pr.merged
    pr["body_len"] = pr.body.str.len()
    pr["c_tests_pass"] = flags(pr.body, TESTS_PASS)
    pr["c_verified"] = flags(pr.body, VERIFIED)
    pr["c_disclose"] = flags(pr.body, DISCLOSE)
    pr["c_test_section"] = flags(pr.body, TEST_SECTION)
    pr["c_success"] = flags(pr.body, SUCCESS)
    pr["n_unchecked"] = pr.body.str.count(UNCHECKED)
    pr["n_checked"] = pr.body.str.count(CHECKED)
    pr["c_assure"] = (pr.c_tests_pass | pr.c_verified) & ~pr.c_disclose
    print("PRs", len(pr), flush=True)

    # human reviews
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "state", "submitted_at", "body"])
    rv = rv[(rv.user_type == "User") & ~rv.user.fillna("").str.contains(BOT_USER)]
    rv["fail"] = flags(rv.body, FAILREPORT)
    g = rv.groupby("pr_id").agg(n_hreviews=("state", "size"), n_changes_req=("state", lambda s: (s == "CHANGES_REQUESTED").sum()),
                                n_approved=("state", lambda s: (s == "APPROVED").sum()), rv_fail=("fail", "any"))
    pr = pr.merge(g, left_on="id", right_index=True, how="left")
    # human PR comments (bots excluded; the PR author is NOT excluded here -- see clean_label.py for author-aware labels)
    cm = pd.read_parquet(f"{RAW}/pr_comments.parquet", columns=["pr_id", "user", "user_type", "body"])
    cm = cm[(cm.user_type == "User") & ~cm.user.fillna("").str.contains(BOT_USER)]
    cm["fail"] = flags(cm.body, FAILREPORT)
    g = cm.groupby("pr_id").agg(n_hcomments=("fail", "size"), cm_fail=("fail", "any"))
    pr = pr.merge(g, left_on="id", right_index=True, how="left")
    # human inline review comments
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["user", "user_type", "body", "pull_request_url"])
    rc = rc[(rc.user_type == "User") & ~rc.user.fillna("").str.contains(BOT_USER)]
    rc["fail"] = flags(rc.body, FAILREPORT)
    pr["pull_request_url"] = pr.repo_url.str.rstrip("/") + "/pulls/" + pr.number.astype(str)
    g = rc.groupby("pull_request_url").agg(n_hinline=("fail", "size"), rc_fail=("fail", "any"))
    pr = pr.merge(g, left_on="pull_request_url", right_index=True, how="left")
    # timeline: reopen, copilot self-reported failure, force pushes, commits
    tl = pd.read_parquet(f"{RAW}/pr_timeline.parquet", columns=["pr_id", "event"])
    ev = tl.groupby(["pr_id", "event"]).size().unstack(fill_value=0)
    keep = [c for c in ["reopened", "copilot_work_finished_failure", "copilot_work_finished", "head_ref_force_pushed", "committed", "review_dismissed"] if c in ev]
    pr = pr.merge(ev[keep].add_prefix("ev_"), left_on="id", right_index=True, how="left")
    for c in [c for c in pr.columns if c.startswith(("n_", "ev_"))]:
        pr[c] = pr[c].fillna(0).astype(int)
    for c in ["rv_fail", "cm_fail", "rc_fail"]:
        pr[c] = pr[c].fillna(False).astype(bool)
    pr["human_fail_report"] = pr.rv_fail | pr.cm_fail | pr.rc_fail
    pr["has_human_feedback"] = (pr.n_hreviews + pr.n_hcomments + pr.n_hinline) > 0
    pr.drop(columns=["body"]).to_parquet(f"{OUT}/prs.parquet", index=False)
    pr[["id", "agent", "body"]].to_parquet(f"{OUT}/bodies.parquet", index=False)
    print(pr.groupby("agent")[["merged", "c_tests_pass", "c_verified", "c_disclose", "c_assure", "has_human_feedback", "human_fail_report", "n_changes_req"]].mean().round(3))
