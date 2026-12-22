"""Tests for the Mainprise prototype (no network, no research data)."""
import json
import re
import math

import numpy as np
import pytest
from scipy.stats import beta as beta_dist
from scipy.stats import binomtest

from mainprise import estimate, holdout, labels, ledger, report
from mainprise._util import extract_refs, pr_key
from mainprise.cli import main as cli_main

SEED = "11" * 32
SEED2 = "22" * 32


def _lane(n, repo="acme/app", start="2026-01-01T00:00:00Z", agent="Copilot", step_s=600):
    t0 = holdout.to_ts(start)
    return [{"repo": repo, "number": i + 1, "merged_at": holdout.iso(t0 + i * step_s), "agent": agent}
            for i in range(n)]


def _schedule_dict(share=0.1, cap=None, probation=None, seeds=(SEED,), starts=("2026-01-01", "2027-01-01")):
    periods = []
    for i, s in enumerate(seeds):
        periods.append({"id": f"P{i + 1}", "start": f"{starts[i]}T00:00:00Z", "end": f"{starts[i + 1]}T00:00:00Z",
                        "share": share if not isinstance(share, (list, tuple)) else share[i],
                        "commitment": holdout.commitment(s), "cap": cap})
    return holdout.seal_dict({"periods": periods, "probation": probation})


def _schedule(*args, **kw):
    """A schedule whose periods carry their committed configuration hash (as commit-seed writes it)."""
    return holdout.Schedule.from_dict(_schedule_dict(*args, **kw))


# ------------------------------------------------------------------------------------------------------- holdout
def test_designation_reproducible_and_key_canonical():
    prs = _lane(500)
    sch = _schedule()
    a = holdout.designate(prs, sch, {"P1": SEED})
    b = holdout.designate(list(reversed(prs)), sch, {"P1": SEED})
    assert [r["designated"] for r in a] == [r["designated"] for r in b]
    assert pr_key("Acme/App", 7) == "acme/app#7"
    assert holdout.uniform(SEED, "acme/app#7") == holdout.uniform(SEED, pr_key("ACME/app", "7"))
    assert holdout.uniform(SEED, "acme/app#7") != holdout.uniform(SEED2, "acme/app#7")
    assert holdout.verify_designations(a, sch, {"P1": SEED}) == []
    assert holdout.verify_designations(a, sch, {"P1": SEED}, prs=prs) == []
    # F13: strict canonical keys
    assert pr_key("Acme/App.git", "12") == "acme/app#12"
    for bad in (5.9, True, "5a", 0, -3, None):
        with pytest.raises(ValueError):
            pr_key("acme/app", bad)
    with pytest.raises(ValueError):
        pr_key("acme", 3)


def test_share_accuracy():
    prs = _lane(20000, step_s=60)
    for s in (0.05, 0.1, 0.3):
        rows = holdout.designate(prs, _schedule(s), {"P1": SEED})
        k = sum(r["designated"] for r in rows)
        # two-sided exact binomial test: the realised share is consistent with s
        assert binomtest(k, len(rows), s).pvalue > 0.001, (s, k)
        assert abs(k / len(rows) - s) < 4 * math.sqrt(s * (1 - s) / len(rows))
    u = np.array([holdout.uniform(SEED, f"o/r#{i}") for i in range(5000)])
    assert 0 <= u.min() and u.max() < 1 and abs(u.mean() - 0.5) < 0.02


def test_commit_reveal_wrong_seed_fails():
    sch = _schedule()
    assert holdout.verify_commitment(SEED, sch.periods[0].commitment)
    assert not holdout.verify_commitment(SEED2, sch.periods[0].commitment)
    assert not holdout.verify_commitment("not hex", sch.periods[0].commitment)
    with pytest.raises(ValueError):
        holdout.designate(_lane(10), sch, {"P1": SEED2})
    rows = holdout.designate(_lane(200), sch, {"P1": SEED})
    assert holdout.verify_designations(rows, sch, {"P1": SEED2})            # discrepancies reported
    tampered = [dict(r) for r in rows]
    flip = next(r for r in tampered if not r["designated"])
    flip["designated"] = flip["provisional"] = True                         # cherry-picked PR added to the audit set
    assert any(flip["key"] in p for p in holdout.verify_designations(tampered, sch, {"P1": SEED}))


def test_per_period_shares_cap_and_probation():
    prs = _lane(4000, step_s=3600 * 4)                                       # spans 2026 into 2027
    sch = _schedule(share=(0.1, 0.3), seeds=(SEED, SEED2), starts=("2026-01-01", "2026-07-01", "2028-01-01"))
    rows = holdout.designate(prs, sch, {"P1": SEED, "P2": SEED2})
    for pid, s in (("P1", 0.1), ("P2", 0.3)):
        rr = [r for r in rows if r["period"] == pid]
        assert abs(sum(r["designated"] for r in rr) / len(rr) - s) < 0.04
    # cap: never more than cap regular designations, kept = smallest u, inclusion = cap / N
    sch_c = _schedule(share=0.2, cap=50)
    rows = holdout.designate(_lane(1000), sch_c, {"P1": SEED})
    d = [r for r in rows if r["designated"]]
    assert len(d) == 50
    assert max(r["u"] for r in d) <= min(r["u"] for r in rows if r["provisional"] and not r["designated"])
    assert all(abs(r["inclusion_prob"] - 50 / 1000) < 1e-12 for r in rows)
    assert holdout.verify_designations(rows, sch_c, {"P1": SEED}) == []
    # probation: first K of each new agent / repo at the higher share
    prs = _lane(300, repo="acme/app") + _lane(300, repo="acme/new", start="2026-03-01T00:00:00Z")
    sch_p = _schedule(share=0.1, probation={"k": 40, "share": 0.5, "by": ["repo"]})
    rows = holdout.designate(prs, sch_p, {"P1": SEED})
    prob = [r for r in rows if r["stratum"] == "probation"]
    assert len(prob) == 80 and all(r["share"] == 0.5 for r in prob)
    assert {r["key"] for r in prob if r["key"].startswith("acme/new")} == {f"acme/new#{i}" for i in range(1, 41)}
    sch_e = _schedule(share=0.1, probation={"k": 40, "share": 0.5, "by": ["repo"], "established": {"repo": ["acme/app"]}})
    rows = holdout.designate(prs, sch_e, {"P1": SEED})
    assert sum(r["stratum"] == "probation" for r in rows) == 40


# ------------------------------------------------------------------------------------------------------- labels
def _pr(n, title, t, author="dev", merged=True, refs=(), shas=(), merge_sha=None, repo="acme/app", agent=None):
    return {"repo": repo, "number": n, "title": title, "author": author, "agent": agent,
            "created_at": t, "merged_at": t if merged else None, "refs": list(refs), "commit_shas": list(shas),
            "merge_commit_sha": merge_sha}


def test_refs_extraction():
    r = extract_refs("Reverts acme/app#12, see #13 and https://github.com/Other/Lib/pull/9. "
                     "This reverts commit abc1234def5678. Not a sha: deadbeef, 1234567, issue&#99;", "acme/app")
    assert "acme/app#12" in r and "acme/app#13" in r and "other/lib#9" in r and "sha:abc1234def5678" in r
    assert not any(x.endswith("#99") for x in r) and "sha:deadbeef" not in r and "sha:1234567" not in r


def test_label_detection_on_synthetic_stream():
    prs = [
        _pr(1, "Add cache layer", "2026-01-01T00:00:00Z", author="Copilot", agent="Copilot",
            shas=["aaaa1111bbbb2222"], merge_sha="m1m1m1m1aaaa"),
        _pr(2, 'Revert "Add cache layer"', "2026-01-05T00:00:00Z", author="alice"),                     # title revert
        _pr(3, "Add metrics", "2026-01-02T00:00:00Z", author="Copilot", agent="Copilot"),
        _pr(4, "fix: metrics crash on empty input", "2026-01-10T00:00:00Z", author="Copilot",
            agent="Copilot", refs=["acme/app#3"]),                                                      # agent fix-forward
        _pr(5, "Refactor parser", "2026-01-03T00:00:00Z", author="bob"),
        _pr(6, "Hotfix parser regression", "2026-02-20T00:00:00Z", author="carol", refs=["acme/app#5"]),  # > 30 days
        _pr(7, "Update docs", "2026-01-04T00:00:00Z", author="dave"),
        _pr(8, "Fix typo in docs", "2026-01-06T00:00:00Z", author="dave", refs=["acme/app#7"]),             # self
        _pr(9, "Bump deps", "2026-01-04T00:00:00Z", author="erin", merge_sha="c0ffee1234567890"),
        _pr(10, "Fix flaky test", "2026-01-05T00:00:00Z", author="frank", merged=False, refs=["acme/app#9"]),  # unmerged
        _pr(11, "Add search", "2026-01-07T00:00:00Z", author="Copilot", agent="Copilot", merge_sha="5ea7c4beef000111"),
        _pr(12, "Speed up search", "2026-01-08T00:00:00Z", author="gina"),
    ]
    commits = [{"repo": "acme/app", "sha": "f00dbabe9999", "title": "Revert search change", "author": "hank",
                "date": "2026-01-09T00:00:00Z", "refs": ["sha:5ea7c4be"]}]
    statuses = [{"repo": "acme/app", "sha": "c0ffee1234567890", "context": "ci", "state": "pending",
                 "created_at": "2026-01-04T00:01:00Z"},
                {"repo": "acme/app", "sha": "c0ffee1234567890", "context": "ci", "state": "failure",
                 "created_at": "2026-01-04T00:10:00Z"}]
    out = {r["key"]: r for r in labels.label_prs(prs, commits, statuses, as_of="2026-03-01T00:00:00Z")}
    assert "acme/app#10" not in out                                    # unmerged PRs get no label
    a = out["acme/app#1"]
    assert a["revert_30d"] and a["fail"] and a["fail_other"] and a["fail_third"]
    b = out["acme/app#3"]                                              # fixed by the same agent account: self
    assert b["fixforward_30d"] and b["fail"] and not b["fail_other"] and not b["fail_third"]
    assert not out["acme/app#5"]["fail"]                               # fix outside the 30-day window
    c = out["acme/app#7"]
    assert c["fail"] and not c["fail_other"]                           # author fixed own PR
    d = out["acme/app#9"]
    assert d["red_main"] is True and d["fail_third"] and not d["fixforward_30d"]   # unmerged fix ignored; red main
    e = out["acme/app#11"]
    assert e["revert_30d"] and e["fail_third"]                         # commit revert via SHA prefix
    assert out["acme/app#12"]["fail"] is False and out["acme/app#12"]["red_main"] is None
    assert out["acme/app#12"]["label_complete"] is True
    late = labels.label_prs(prs, as_of="2026-01-20T00:00:00Z")
    assert {r["key"]: r for r in late}["acme/app#12"]["label_complete"] is False
    # backports and cherry-picks are not evidence of failure
    bp = [_pr(1, "Add Y", "2026-01-01T00:00:00Z", author="alice"),
          _pr(2, "[release/1.2] Fix: Add Y", "2026-01-02T00:00:00Z", author="bob", refs=["acme/app#1"]),
          _pr(3, "Backport fix for Y to 1.x", "2026-01-02T00:00:00Z", author="bob", refs=["acme/app#1"])]
    assert not labels.label_prs(bp)[0]["fail"]
    # third tier: fix-forward by another agent account counts as other, not third
    prs2 = [_pr(1, "Add X", "2026-01-01T00:00:00Z", author="alice"),
            _pr(2, "Fix X", "2026-01-02T00:00:00Z", author="devin-ai-integration[bot]", refs=["#1"])]
    prs2[1]["refs"] = extract_refs("Fixes #1", "acme/app")
    r = labels.label_prs(prs2)[0]
    assert r["fail_other"] and not r["fail_third"]


# ------------------------------------------------------------------------------------------------------- estimates
def test_clopper_pearson_matches_scipy():
    for x, n in [(0, 10), (1, 10), (3, 137), (12, 137), (50, 50), (7, 1000)]:
        lo, hi = estimate.clopper_pearson(x, n)
        ci = binomtest(x, n).proportion_ci(0.95, method="exact")
        assert lo == pytest.approx(ci.low, abs=1e-9) and hi == pytest.approx(ci.high, abs=1e-9)
        if 0 < x < n:
            assert lo == pytest.approx(beta_dist.ppf(0.025, x, n - x + 1))


def test_anytime_valid_coverage_with_peeking():
    """P(p > upper bound at ANY step) <= alpha, on 2,000 simulated Bernoulli streams, peeking after every outcome."""
    rng = np.random.default_rng(20261210)
    T, S = 400, 2000
    for p in (0.01, 0.05, 0.15):
        X = rng.random((S, T)) < p
        xs = np.cumsum(X, axis=1)
        ns = np.arange(1, T + 1)[None, :]
        viol = estimate.cs_violated(p, xs, ns).any(axis=1)
        assert viol.mean() <= 0.05, (p, viol.mean())
        # the bisection bound agrees with the exact check on the realised grid
        sub = xs[:200]
        ub = estimate.bbm_upper(sub, np.broadcast_to(ns, sub.shape))
        assert np.mean((p > ub) != estimate.cs_violated(p, sub, np.broadcast_to(ns, sub.shape))) < 1e-3
    # the bound is conservative relative to a fixed-n Clopper-Pearson upper end, and shrinks with n
    assert estimate.bbm_upper(5, 200) > estimate.clopper_pearson(5, 200)[1]
    assert estimate.bbm_upper(10, 2000) < estimate.bbm_upper(1, 200)


def test_escape_rate_weights_and_units():
    # two periods, shares 10% and 50%: the IPW estimate recovers the lane rate, not the audited mix
    rng = np.random.default_rng(1)
    rows = []
    for pid, N, s, p in (("A", 20000, 0.1, 0.02), ("B", 20000, 0.5, 0.08)):
        for i in range(N):
            des = rng.random() < s
            rows.append({"key": f"o/r#{pid}{i}", "period": pid, "stratum": "regular", "lane_at": f"2026-0{1 if pid == 'A' else 2}",
                         "designated": des, "inclusion_prob": s, "share": s,
                         "fail": bool(rng.random() < p) if des else None})
    e = estimate.escape_rate(rows, "fail", "label units: test")
    o = e["overall"]
    assert o["method"].startswith("Fay-Feuer")
    assert abs(o["rate"] - 0.05) < 0.006 and o["lo"] < 0.05 < o["hi"]
    naive = sum(r["fail"] for r in rows if r["designated"]) / sum(r["designated"] for r in rows)
    assert naive > 0.06                                               # unweighted would be biased upward
    assert e["units"] == "label units: test"
    assert e["per_period"][0]["method"] == "Clopper-Pearson"


def test_defect_units_and_comparisons():
    V = labels.STUDY_E_COMMENT_LABEL
    d = estimate.defect_units(17, 10000, V["precision"], V["recall"], rho=V["rho"], unit=V["unit"], source=V["source"])
    assert d["rate"] == pytest.approx(0.0017 * 0.5932 / 0.3053)
    assert d["lo"] < d["rate"] < d["hi"] and "ASSUMPTION" in d["assumption"]
    assert d["source"] == V["source"] and d["unit"] == V["unit"]
    # F04: the Beta margins reproduce the source intervals (unrounded, skewed), not a symmetric approximation
    a, b = estimate.beta_from_quantiles(*V["recall"][1:])
    assert beta_dist.ppf(0.025, a, b) == pytest.approx(0.2384, abs=1e-5)
    assert beta_dist.ppf(0.975, a, b) == pytest.approx(0.4009, abs=1e-5)
    # joint draws: positive correlation between precision and recall narrows the ratio's interval
    d0 = estimate.defect_units(17, 10000, V["precision"], V["recall"], rho=0.0)
    assert (d["hi"] - d["lo"]) < (d0["hi"] - d0["lo"])
    # no escape found: no point value, only an interval
    z = estimate.defect_units(0, 500, V["precision"], V["recall"])
    assert z["rate"] is None and z["hi"] > 0
    c = estimate.lane_vs_control([{"fail": i < 30} for i in range(1000)], [{"fail": i < 10} for i in range(1000)])
    assert c["difference"]["rate"] == pytest.approx(0.02) and c["difference"]["lo"] > 0
    rows = [{"key": f"o/r#{i}", "designated": True, "fail": i % 4 == 0, "period": "P", "lane_at": "x"} for i in range(40)]
    appr = {f"o/r#{i}": (["coderabbitai[bot]"] if i % 2 else ["alice"]) for i in range(40)}
    pa = estimate.per_approver(rows, appr, "fail", ai_reviewers={"coderabbitai[bot]"})
    assert {a["approver"]: a["escapes"] for a in pa} == {estimate.HUMANS: 10, "coderabbitai[bot]": 0}
    pa = estimate.per_approver(rows, appr, "fail", ai_reviewers={"coderabbitai[bot]"}, pool_humans=False)
    assert {a["approver"]: a["escapes"] for a in pa} == {"alice": 10, "coderabbitai[bot]": 0}
    # F17: a bot that is not on the AI list keeps its own row; it is never pooled with humans
    appr2 = {k: (["acme-ai-reviewer[bot]"] if v == ["alice"] else v) for k, v in appr.items()}
    pa = {a["approver"]: a for a in estimate.per_approver(rows, appr2, "fail", ai_reviewers={"coderabbitai[bot]"})}
    assert estimate.HUMANS not in pa and pa["acme-ai-reviewer[bot]"]["kind"] == "unlisted_bot"


def test_ledger():
    prs = [
        {"repo": "o/r", "number": 1, "merged_at": "2026-01-02T00:00:00Z",
         "reviews": [{"user": "coderabbitai[bot]", "state": "APPROVED", "submitted_at": "2026-01-01T00:00:00Z"}]},
        {"repo": "o/r", "number": 2, "merged_at": "2026-01-02T00:00:00Z",
         "reviews": [{"user": "coderabbitai[bot]", "state": "APPROVED", "submitted_at": "2026-01-01T00:00:00Z"},
                     {"user": "alice", "state": "APPROVED", "submitted_at": "2026-01-01T00:00:00Z"}]},
        {"repo": "o/r", "number": 3, "merged_at": "2026-01-02T00:00:00Z",
         "reviews": [{"user": "copilot-pull-request-reviewer[bot]", "state": "COMMENTED",
                      "submitted_at": "2026-01-01T00:00:00Z"},
                     {"user": "alice", "state": "APPROVED", "submitted_at": "2026-01-05T00:00:00Z"}]},  # after merge
        {"repo": "o/r", "number": 4, "merged_at": None, "reviews": []},
    ]
    L = ledger.build_ledger(prs)
    assert L["merged_prs"] == 3
    assert L["merges"] == {"human_approved": 1, "ai_only_approved": 1, "unlisted_bot_approved": 0,
                           "ai_reviewed_no_approval": 1, "unlisted_bot_reviewed_no_approval": 0, "no_review": 0}
    assert L["ai_only_merge_share"] == pytest.approx(1 / 3)
    acc = {a["account"]: a for a in L["accounts"]}
    assert acc["coderabbitai[bot]"]["ai_reviewer"] and acc["coderabbitai[bot]"]["sole_approver_merges"] == 1
    assert "alice" not in acc
    assert not acc[ledger.HUMAN_POOL]["ai_reviewer"]
    explicit = ledger.build_ledger(prs, include_human_accounts=True)
    assert any(a["account"] == "alice" for a in explicit["accounts"])
    ai = {a.lower() for a in ledger.DEFAULT_AI_REVIEWERS}
    assert [ledger.in_lane(p, ai) for p in prs[:3]] == [True, False, False]
    assert ledger.in_lane(prs[2], ai, "no_human_approval")


# ------------------------------------------------------------------------------------------------------- report
def _report_inputs(n=3000, share=0.1, p=0.02, seed=3):
    rng = np.random.default_rng(seed)
    prs = _lane(n, step_s=1800)
    sch = _schedule(share)
    des = holdout.designate(prs, sch, {"P1": SEED})
    labs = [{"key": r["key"], "fail": bool(rng.random() < p), "fail_other": False, "fail_third": False,
             "label_complete": True} for r in des]
    audits = [{"key": r["key"], "audited": True, "audit_fail": bool(rng.random() < 3 * p)}
              for r in des if r["designated"]][:-3]
    return prs, sch, des, labs, audits


OWN_VALIDATION = {"name": "the buyer's comment label (test figures)", "precision": (0.7, 0.6, 0.8),
                  "recall": (0.5, 0.4, 0.6), "rho": 0.2, "unit": "reported defects of any kind (test unit)",
                  "source": "test validation: 300 PRs double-annotated by the buyer's reviewers"}


def test_report_never_says_certif():
    prs, sch, des, labs, audits = _report_inputs()
    for k, pr in enumerate(prs):
        pr["reviews"] = [{"user": "coderabbitai[bot]" if k % 3 else "alice", "state": "APPROVED",
                          "submitted_at": "2025-12-31T00:00:00Z"}]
    rng = np.random.default_rng(9)
    for a in audits:
        a["comment_fail"] = bool(rng.random() < 0.05)                 # a research-style label with its own validation
    md = report.build(des, labs, audits, outcomes=("fail", "audit_fail", "comment_fail"),
                      lane_name="Certified lane of CertifyCo", schedule=sch, seeds_revealed=True,
                      as_of="2027-02-01", banner="A certified banner.\nSecond line.",
                      approvers=ledger.approvers_by_pr(prs), ai_reviewers={"coderabbitai[bot]"},
                      ledger=ledger.build_ledger(prs), control_rows=[{"fail": i < 5} for i in range(500)],
                      notes=["certification is not offered"], defect_for="comment_fail",
                      defect_validation=OWN_VALIDATION)
    assert "certif" not in md.lower()
    for must in ("per 1,000", "label units", "Clopper-Pearson", "Anytime-valid", "precision 0.59", "recall 0.31",
                 "What this report cannot claim", "Drift", "ASSUMPTION", "audit units",
                 OWN_VALIDATION["source"], OWN_VALIDATION["unit"], "Outcome compared: `fail`",
                 "red main not computed", "one AI annotator without human adjudication"):
        assert must in md, must
    with pytest.raises(ValueError):
        report._guard("this lane is certified")


def test_vocabulary_guard_redacts_whole_words():
    """F22: user text cannot carry certification, guarantee, safety or within-budget claims; whole words go."""
    out = report._clean("This lane is safe, guaranteed and within budget. Certified. Safety first; within the budget.")
    for bad in ("safe", "guarant", "within budget", "certif", "ied", "within the budget"):
        assert bad not in out.lower(), (bad, out)
    assert out.count("[term not used]") == 6
    prs, sch, des, labs, audits = _report_inputs(n=400)
    md = report.build(des, labs, audits, lane_name="Guaranteed safe lane",
                      banner="This lane is safe, guaranteed and within budget. Certified.")
    assert "# Running Fix: [term not used] [term not used] lane" in md


def test_defect_units_opt_in_and_refusals(tmp_path):
    """F02/F15: no defect units by default; refused for the metadata label without its own validation, refused with
    Study E's comment-label figures, refused for a human audit verdict; allowed with the outcome's own figures,
    whose source the report prints."""
    prs, sch, des, labs, audits = _report_inputs(n=1500)
    md = report.build(des, labs, audits, outcomes=("fail", "audit_fail"))
    assert "In defect units" not in md and "defects per 1,000" not in md
    with pytest.raises(ValueError, match="no precision / recall of its own"):
        report.build(des, labs, audits, outcomes=("fail",), defect_for="fail")
    with pytest.raises(ValueError, match="different label"):
        report.build(des, labs, audits, outcomes=("fail",), defect_for="fail",
                     defect_validation=labels.STUDY_E_COMMENT_LABEL)
    with pytest.raises(ValueError, match="reference standard"):
        report.build(des, labs, audits, outcomes=("audit_fail",), defect_for="audit_fail",
                     defect_validation=OWN_VALIDATION)
    with pytest.raises(ValueError):
        report.build(des, labs, audits, outcomes=("fail",), defect_for="fail",
                     defect_validation={k: v for k, v in OWN_VALIDATION.items() if k != "source"})
    md = report.build(des, labs, audits, outcomes=("fail",), defect_for="fail", defect_validation=OWN_VALIDATION)
    assert "In defect units" in md and OWN_VALIDATION["source"] in md and OWN_VALIDATION["unit"] in md
    # the CLI is off by default and refuses --defect-for fail without that label's own figures
    _write = lambda name, rows: (tmp_path / name).write_text("".join(json.dumps(r) + "\n" for r in rows))  # noqa: E731
    _write("des.jsonl", des)
    _write("lab.jsonl", labs)
    base = ["report", "--designations", str(tmp_path / "des.jsonl"), "--labels", str(tmp_path / "lab.jsonl"),
            "--out", str(tmp_path / "rf.md")]
    assert cli_main(base) == 0 and "In defect units" not in (tmp_path / "rf.md").read_text()
    assert cli_main(base + ["--defect-for", "fail"]) == 1
    (tmp_path / "v.json").write_text(json.dumps(OWN_VALIDATION))
    assert cli_main(base + ["--defect-for", "fail", "--defect-validation", str(tmp_path / "v.json")]) == 0
    assert OWN_VALIDATION["source"] in (tmp_path / "rf.md").read_text()


def _rows_from(pis, y, rng, key_prefix="o/r#", t0="2026-01-01T00:00:00Z"):
    """Lane rows in lane order with pre-set inclusion probabilities and true outcomes y (label known if designated)."""
    t = holdout.to_ts(t0)
    rows = []
    for i, (pi, yi) in enumerate(zip(pis, y)):
        des = bool(rng.random() < pi)
        rows.append({"key": f"{key_prefix}{i + 1}", "period": "P1", "lane_at": holdout.iso(t + 60 * i),
                     "stratum": "probation" if pi > min(pis) else "regular", "share": pi, "inclusion_prob": pi,
                     "designated": des, "fail": bool(yi) if des else None})
    return rows


def test_weighted_confidence_sequence_coverage():
    """F01/F16: with unequal inclusion probabilities the anytime-valid bound must still cover the lane's running
    rate. Adversarial probation case: the first 200 PRs (audited at 100%) never fail, the next 2,000 (audited at 5%)
    fail at 8%. 1,000 simulated lanes, the bound checked after every lane PR."""
    rng = np.random.default_rng(20261210)
    for pis, ps in ((np.r_[np.ones(200), np.full(2000, 0.05)], np.r_[np.zeros(200), np.full(2000, 0.08)]),
                    (np.r_[np.full(800, 0.05), np.full(800, 0.5)], np.r_[np.full(800, 0.02), np.full(800, 0.19)]),
                    (np.r_[np.full(800, 0.5), np.full(800, 0.05)], np.r_[np.full(800, 0.19), np.full(800, 0.02)])):
        S = 1000
        viol = 0
        for _ in range(S):
            y = rng.random(len(ps)) < ps
            d = rng.random(len(pis)) < pis
            viol += estimate.ipw_violated(y, pis, (d & y).astype(float))
        assert viol / S <= 0.05, viol / S
    # the bisection bound agrees with the violation check
    y = rng.random(2200) < np.r_[np.zeros(200), np.full(2000, 0.08)]
    pis = np.r_[np.ones(200), np.full(2000, 0.05)]
    dy = ((rng.random(2200) < pis) & y).astype(float)
    ub = float(estimate.ipw_upper(pis, dy)[0])
    cx = float(np.sum(dy / pis))
    thr = math.log(1 / 0.05)
    assert estimate.ipw_log_mixture(2200 * ub * 1.001, cx, 0.05) >= thr > estimate.ipw_log_mixture(2200 * ub * 0.999,
                                                                                                     cx, 0.05)


def test_anytime_bound_labelled_lane_or_stream():
    """F01/F16: the bound is called a bound on the lane's rate only when it is one."""
    rng = np.random.default_rng(4)
    # unequal shares (probation): weighted bound, scope lane, never below the weighted point estimate here
    pis = np.r_[np.ones(200), np.full(2000, 0.05)]
    y = rng.random(2200) < np.r_[np.zeros(200), np.full(2000, 0.08)]
    rows = _rows_from(pis, y, rng)
    e = estimate.escape_rate(rows, "fail", "label units: test")
    av = e["anytime_valid"]
    assert av["scope"] == "lane" and av["method"].startswith("design-based") and not av["assumes_constant_rate"]
    assert av["upper"] >= e["overall"]["rate"] and av["upper"] >= y.mean()
    assert "5%, 100%" in av["note"]
    md = report.build(rows, None, None, outcomes=("fail",))
    assert "no constant-rate assumption" in md
    # equal shares in every row, but in two strata: still the equal-probability (beta-binomial) lane bound
    rows_eq = _rows_from(np.full(1000, 0.1), rng.random(1000) < 0.05, rng)
    for r in rows_eq[:100]:
        r["stratum"] = "probation"
    e = estimate.escape_rate(rows_eq, "fail")
    assert e["anytime_valid"]["scope"] == "lane" and e["anytime_valid"]["assumes_constant_rate"]
    assert "assuming a constant failure rate" in report.build(rows_eq, None, None, outcomes=("fail",))
    # a binding cap: the bound describes the audited PRs only; no 'the lane's rate is below' sentence
    sch = _schedule(share=0.3, cap=40)
    des = holdout.designate(_lane(1000), sch, {"P1": SEED})
    labs = [{"key": r["key"], "fail": bool(rng.random() < 0.05)} for r in des]
    e = estimate.escape_rate(report.merge_rows(des, labs), "fail")
    assert e["anytime_valid"]["scope"] == "audited_stream" and e["cap_binding"]
    md = report.build(des, labs, None, outcomes=("fail",), schedule=sch)
    assert "the lane's rate is below" not in md
    assert "not a bound on the lane's rate" in md and "audited PRs only, not the lane" in md


def test_uncovered_strata_are_reported():
    """F05: lane PRs in strata with no audited PR are counted and the extrapolation is stated."""
    rng = np.random.default_rng(5)
    rows = _rows_from(np.full(600, 0.2), rng.random(600) < 0.05, rng)
    for r in rows[:50]:
        r.update(stratum="probation", share=0.5, inclusion_prob=0.5, designated=False, fail=None)
    e = estimate.escape_rate(rows, "fail")
    assert e["overall"]["lane_prs_without_audits"] == 50
    assert "50 of the 600 lane PRs are in periods or strata with no audited PR" in report.build(rows, None, None)


def test_lane_vs_control_uses_its_own_outcome():
    """F06: the comparison outcome is its own setting, printed in the report, not the defect-units outcome."""
    prs, sch, des, labs, audits = _report_inputs(n=800)
    ctrl = [{"fail": i < 5, "fail_other": i < 50} for i in range(500)]
    md = report.build(des, labs, audits, outcomes=("fail",), control_rows=ctrl, control_outcome="fail_other")
    assert "Outcome compared: `fail_other`" in md and "| Human-reviewed control | 500 | 50 |" in md


def test_ledger_unlisted_bot_is_not_no_review():
    """F17: an approval by a bot that is not on the AI list is its own category, never 'no review'."""
    pr = {"repo": "o/r", "number": 9, "merged_at": "2026-01-02T00:00:00Z",
          "reviews": [{"user": "acme-ai-reviewer[bot]", "user_type": "Bot", "state": "APPROVED",
                       "submitted_at": "2026-01-01T00:00:00Z"}]}
    ai = {a.lower() for a in ledger.DEFAULT_AI_REVIEWERS}
    assert ledger.classify_merge(pr, ai) == "unlisted_bot_approved"
    L = ledger.build_ledger([pr])
    assert L["merges"]["no_review"] == 0 and L["merges"]["unlisted_bot_approved"] == 1
    assert L["unlisted_bot_approvers"] == {"acme-ai-reviewer[bot]": 1}
    typed = dict(pr, reviews=[dict(pr["reviews"][0], user="reviewbot-acme")])          # Bot by user_type only
    assert ledger.classify_merge(typed, ai) == "unlisted_bot_approved"
    assert "reviewbot-acme" in ledger.bot_accounts([typed])


def test_label_units_say_when_red_main_was_not_computed():
    """F23: without CI statuses the units text does not claim red main."""
    assert "red main not computed" in labels.label_units(False)["fail"]
    assert "red main not computed" not in labels.label_units(True)["fail"]
    prs, sch, des, labs, audits = _report_inputs(n=300)
    assert "red main not computed" in report.build(des, labs, audits)


# ------------------------------------------------------------------------------------------------------- verifier
def _verify_case(n=400, probation=None):
    prs = _lane(n, repo="org/app", step_s=3600)
    sch = _schedule(share=0.1, probation=probation)
    rows = holdout.designate(prs, sch, {"P1": SEED})
    return prs, sch, rows


def test_verifier_catches_tampering():
    """F07/F14: verification re-derives every row from the lane PR list, the schedule and the revealed seeds and
    diffs it field by field. Each tampering below passed the old verifier."""
    import copy
    seeds = {"P1": SEED}
    prs, sch, rows = _verify_case()
    assert holdout.verify_designations(rows, sch, seeds, prs=prs) == []
    target = next(r for r in rows if r["designated"])
    k = target["key"]

    # 1. a designated PR quietly un-designated by lowering its share
    t = copy.deepcopy(rows)
    r = next(x for x in t if x["key"] == k)
    r.update(share=r["u"] * 0.999, inclusion_prob=r["u"] * 0.999, provisional=False, designated=False)
    assert any(k in p and "share" in p for p in holdout.verify_designations(t, sch, seeds, prs=prs))
    assert holdout.verify_designations(t, sch, seeds)                  # caught even without the lane list
    # 2. a designated PR omitted from the file: caught against the lane PR list
    t = [x for x in rows if x["key"] != k]
    probs = holdout.verify_designations(t, sch, seeds, prs=prs)
    assert probs == [f"{k}: lane PR missing from the designation file (it would have been designated)"]
    # 3. key rewritten in a non-canonical form (changes u)
    t = copy.deepcopy(rows)
    r = next(x for x in t if x["key"] == k)
    r["key"] = k.upper()
    r["u"] = holdout.uniform(SEED, r["key"])
    assert any("not a canonical PR key" in p for p in holdout.verify_designations(t, sch, seeds, prs=prs))
    # 4. duplicated rows
    t = rows + [copy.deepcopy(x) for x in rows if not x["designated"]][:5]
    assert any("listed more than once" in p for p in holdout.verify_designations(t, sch, seeds, prs=prs))
    # 5. period relabelled: lane time outside the stated period
    sch2 = _schedule(share=0.1, seeds=(SEED, SEED2), starts=("2026-01-01", "2026-01-10", "2027-01-01"))
    rows2 = holdout.designate(prs, sch2, {"P1": SEED, "P2": SEED2})
    t = copy.deepcopy(rows2)
    r = next(x for x in t if x["period"] == "P1" and x["designated"])
    r["period"] = "P2"
    r["u"] = holdout.uniform(SEED2, r["key"])
    r["designated"] = r["provisional"] = r["u"] < 0.1
    assert any("outside its period" in p
               for p in holdout.verify_designations(t, sch2, {"P1": SEED, "P2": SEED2}, prs=prs))
    # 6. probation rows relabelled as regular
    prs6, sch6, rows6 = _verify_case(probation={"k": 20, "share": 1.0, "by": ["repo"]})
    assert sum(x["stratum"] == "probation" for x in rows6) == 20
    t = copy.deepcopy(rows6)
    for x in t:
        if x["stratum"] == "probation":
            x.update(stratum="regular", share=0.1, inclusion_prob=0.1, provisional=x["u"] < 0.1,
                     designated=x["u"] < 0.1)
    assert any("stratum" in p for p in holdout.verify_designations(t, sch6, seeds, prs=prs6))
    # 7. a PR in the file that the lane list does not have, and an agent changed
    t = copy.deepcopy(rows)
    t[0]["agent"] = "Other"
    assert any("agent" in p for p in holdout.verify_designations(t, sch, seeds, prs=prs))
    assert any("not in the lane PR list" in p for p in holdout.verify_designations(rows, sch, seeds, prs=prs[1:]))


def test_config_hash_binds_share_cap_and_probation():
    """F08: share, cap, dates and probation are committed with the seed; changing them after the fact is caught."""
    seeds = {"P1": SEED}
    d = _schedule_dict(share=0.1, probation={"k": 5, "share": 1.0, "by": ["agent"]})
    sch = holdout.Schedule.from_dict(d)
    pub = {"P1": sch.periods[0].config_hash}
    prs = _lane(400, repo="org/app", step_s=3600)
    rows = holdout.designate(prs, sch, seeds, require_config_hash=True)
    assert holdout.verify_designations(rows, sch, seeds, prs=prs, published=pub) == []
    # share lowered after seeing u, with the stored hash left in place: the schedule no longer loads
    for change in ({"share": 0.019}, {"cap": 3}, {"end": "2026-12-01T00:00:00Z"}):
        bad = {**d, "periods": [dict(d["periods"][0], **change)]}
        with pytest.raises(ValueError, match="configuration hash"):
            holdout.Schedule.from_dict(bad)
    bad = {**d, "probation": {"k": 5, "share": 1.0, "by": ["agent"], "established": {"agent": ["Copilot"]}}}
    with pytest.raises(ValueError, match="configuration hash"):
        holdout.Schedule.from_dict(bad)
    # ... and re-sealed: it loads, but no longer matches the hash published before the period
    resealed = holdout.Schedule.from_dict(holdout.seal_dict({**d, "periods": [dict(d["periods"][0], share=0.019)]}))
    rows_b = holdout.designate(prs, resealed, seeds)
    probs = holdout.verify_designations(rows_b, resealed, seeds, prs=prs, published=pub)
    assert probs == ["period P1: configuration differs from the published configuration hash"]
    # a schedule with no configuration hash at all is not verified, and the CLI path refuses to designate with it
    raw = holdout.Schedule.from_dict({**d, "periods": [dict(d["periods"][0], config_hash=None)]})
    assert any("no configuration hash" in p for p in holdout.verify_designations(rows, raw, seeds, prs=prs))
    with pytest.raises(ValueError, match="no configuration hash"):
        holdout.designate(prs, raw, seeds, require_config_hash=True)


def test_seed_reuse_and_duplicate_prs_rejected():
    """F10, F12: a seed may not serve two periods; a PR may not appear twice."""
    with pytest.raises(ValueError, match="reused"):
        _schedule(seeds=(SEED, SEED), starts=("2026-01-01", "2026-02-01", "2026-03-01"))
    sch = _schedule(seeds=(SEED, SEED2), starts=("2026-01-01", "2026-02-01", "2026-03-01"))
    nocommit = holdout.Schedule(periods=[holdout.Period(p.id, p.start, p.end, p.share, "") for p in sch.periods])
    with pytest.raises(ValueError, match="reused"):
        holdout.designate(_lane(10), nocommit, {"P1": SEED, "P2": SEED}, require_commitment=False)
    prs = _lane(100)
    with pytest.raises(ValueError, match="more than once"):
        holdout.designate(prs + prs[:5], _schedule(), {"P1": SEED})
    with pytest.raises(ValueError, match="more than once"):              # same PR, key spelled differently
        holdout.designate(prs + [dict(prs[0], repo="ACME/app.git")], _schedule(), {"P1": SEED})


def test_probation_is_case_insensitive_and_window_bound():
    """F11: 'Copilot' and 'copilot' share one probation budget; PRs before the first period do not count."""
    prs = [dict(p, agent=("Copilot" if i % 2 else "copilot")) for i, p in enumerate(_lane(40))]
    rows = holdout.designate(prs, _schedule(probation={"k": 5, "share": 1.0, "by": ["agent"]}), {"P1": SEED})
    assert sum(r["stratum"] == "probation" for r in rows) == 5
    early = _lane(10, start="2025-12-01T00:00:00Z")
    rows = holdout.designate(early + _lane(40, start="2026-01-01T00:00:00Z")[10:],
                             _schedule(probation={"k": 5, "share": 1.0, "by": ["agent"]}), {"P1": SEED})
    assert [r["key"] for r in rows if r["stratum"] == "probation"] == [f"acme/app#{i}" for i in range(11, 16)]
    est = _schedule(probation={"k": 5, "share": 1.0, "by": ["agent"], "established": {"agent": ["COPILOT"]}})
    assert sum(r["stratum"] == "probation" for r in holdout.designate(prs, est, {"P1": SEED})) == 0


def test_beacon_changes_designations_and_is_required():
    """F09: with a public beacon round, designations depend on a value published after the period."""
    d = _schedule_dict()
    d = holdout.seal_dict({**d, "periods": [dict(d["periods"][0], beacon="drand:quicknet:round 123")]})
    sch = holdout.Schedule.from_dict(d)
    prs = _lane(300)
    with pytest.raises(ValueError, match="beacon"):
        holdout.designate(prs, sch, {"P1": SEED})
    a = holdout.designate(prs, sch, {"P1": SEED}, beacons={"P1": "beacon-value-1"})
    b = holdout.designate(prs, sch, {"P1": SEED}, beacons={"P1": "beacon-value-2"})
    assert [r["designated"] for r in a] != [r["designated"] for r in b]
    assert holdout.verify_designations(a, sch, {"P1": SEED}, prs=prs, beacons={"P1": "beacon-value-1"}) == []
    assert holdout.verify_designations(a, sch, {"P1": SEED}, prs=prs, beacons={"P1": "beacon-value-2"})


def test_cli_end_to_end(tmp_path):
    prs, sch, des, labs, audits = _report_inputs(n=800)
    sched = {"periods": [{"id": "P1", "start": "2026-01-01T00:00:00Z", "end": "2027-01-01T00:00:00Z", "share": 0.1}]}
    # F20: commit-seed without the schedule fails cleanly and writes nothing
    assert cli_main(["commit-seed", "--period", "P1", "--seeds", str(tmp_path / "seeds.json"), "--seed", SEED,
                     "--schedule", str(tmp_path / "schedule.json")]) == 2
    assert not (tmp_path / "seeds.json").exists()
    (tmp_path / "schedule.json").write_text(json.dumps(sched))
    assert cli_main(["commit-seed", "--period", "P1", "--seeds", str(tmp_path / "seeds.json"), "--seed", SEED,
                     "--schedule", str(tmp_path / "schedule.json"), "--published", str(tmp_path / "pub.json")]) == 0
    stored = json.loads((tmp_path / "schedule.json").read_text())["periods"][0]
    assert stored["commitment"] == holdout.commitment(SEED)
    assert json.loads((tmp_path / "pub.json").read_text()) == {"P1": stored["config_hash"]}
    with open(tmp_path / "prs.jsonl", "w") as f:
        for p in prs:
            f.write(json.dumps(dict(p, title="Change", author="Copilot")) + "\n")
    S, D, P = str(tmp_path / "schedule.json"), str(tmp_path / "des.jsonl"), str(tmp_path / "prs.jsonl")
    assert cli_main(["designate", "--prs", P, "--schedule", S, "--seeds", str(tmp_path / "seeds.json"),
                     "--out", D]) == 0
    verify = ["designate", "--schedule", S, "--seeds", str(tmp_path / "seeds.json"), "--verify", D]
    assert cli_main(verify) == 2                                         # needs the lane PR list
    assert cli_main(verify + ["--prs", P, "--published", str(tmp_path / "pub.json")]) == 0
    assert cli_main(verify + ["--lane-from-file"]) == 0
    (tmp_path / "bad.json").write_text(json.dumps({"P1": SEED2}))
    assert cli_main(["designate", "--schedule", S, "--seeds", str(tmp_path / "bad.json"), "--verify", D,
                     "--prs", P]) == 1
    # an un-designated PR in the published file fails verification
    rows = [json.loads(x) for x in open(D)]
    victim = next(r for r in rows if r["designated"])
    victim.update(designated=False, provisional=False, share=0.0, inclusion_prob=0.0)
    (tmp_path / "tampered.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if r is not None))
    assert cli_main(["designate", "--schedule", S, "--seeds", str(tmp_path / "seeds.json"),
                     "--verify", str(tmp_path / "tampered.jsonl"), "--prs", P]) == 1
    # editing the share after the hash was committed: the schedule no longer loads
    edited = json.loads((tmp_path / "schedule.json").read_text())
    edited["periods"][0]["share"] = 0.05
    (tmp_path / "edited.json").write_text(json.dumps(edited))
    assert cli_main(["designate", "--prs", P, "--schedule", str(tmp_path / "edited.json"), "--seeds",
                     str(tmp_path / "seeds.json"), "--out", str(tmp_path / "x.jsonl")]) == 1
    # seed reuse across periods is refused by commit-seed
    two = {"periods": [sched["periods"][0], {"id": "P2", "start": "2027-01-01T00:00:00Z",
                                             "end": "2028-01-01T00:00:00Z", "share": 0.1}]}
    (tmp_path / "two.json").write_text(json.dumps(two))
    assert cli_main(["commit-seed", "--period", "P1", "--seeds", str(tmp_path / "s2.json"), "--seed", SEED,
                     "--schedule", str(tmp_path / "two.json")]) == 0
    assert cli_main(["commit-seed", "--period", "P2", "--seeds", str(tmp_path / "s2.json"), "--seed", SEED,
                     "--schedule", str(tmp_path / "two.json")]) == 2
    assert cli_main(["label", "--prs", P, "--out", str(tmp_path / "lab.jsonl"), "--as-of", "2027-03-01"]) == 0
    assert cli_main(["ledger", "--prs", P, "--out", str(tmp_path / "ledger.json")]) == 0
    with open(tmp_path / "aud.jsonl", "w") as f:
        for a in audits:
            f.write(json.dumps(a) + "\n")
    assert cli_main(["report", "--designations", D, "--labels", str(tmp_path / "lab.jsonl"),
                     "--audits", str(tmp_path / "aud.jsonl"), "--schedule", S, "--seeds-revealed",
                     "--ledger", str(tmp_path / "ledger.json"), "--prs", P, "--as-of", "2027-03-01",
                     "--out", str(tmp_path / "rf.md")]) == 0
    md = (tmp_path / "rf.md").read_text()
    assert "Running Fix" in md and "certif" not in md.lower() and "In defect units" not in md
    assert "Labels as of:** 2027-03-01" in md and stored["config_hash"] in md


# ------------------------------------------------------------------------------------------------------- second review
def _probation_rows(fail_rate=0.0, seed=8, outcome="comment_fail"):
    """200 PRs audited at 100% (probation), then 2,000 at 5%; outcome known for designated PRs."""
    rng = np.random.default_rng(seed)
    t = holdout.to_ts("2026-01-01T00:00:00Z")
    rows = []
    for i, pi in enumerate(np.r_[np.ones(200), np.full(2000, 0.05)]):
        des = bool(rng.random() < pi)
        rows.append({"key": f"o/r#{i + 1}", "period": "P1", "lane_at": holdout.iso(t + 60 * i),
                     "stratum": "probation" if pi == 1 else "regular", "share": float(pi), "inclusion_prob": float(pi),
                     "designated": des, outcome: bool(rng.random() < fail_rate) if des else None})
    return rows


def test_defect_units_keep_the_label_interval():
    """New 1 / F15: the rate is drawn so that it keeps its reported interval. With no escape under unequal shares,
    the defect-unit upper end is not below the label-unit upper end times the smallest plausible precision / recall."""
    V = dict(OWN_VALIDATION, outcome="comment_fail")
    rows = _probation_rows()
    e = estimate.escape_rate(rows, "comment_fail")
    o = e["overall"]
    assert o["escapes"] == 0 and o["method"].startswith("Fay-Feuer")
    md = report.build(rows, None, None, outcomes=("comment_fail",), defect_for="comment_fail", defect_validation=V)
    d = estimate.defect_units(0, o["audited"], V["precision"], V["recall"], rate=o["rate"], rho=V["rho"],
                              ff_weights=o["ff_weights"], ff_counts=o["ff_counts"])
    assert d["rate"] is None
    assert d["hi"] >= o["hi"] * V["precision"][1] / V["recall"][2]
    assert f"0.0 to {1000 * d['hi']:.1f}" in md
    # the rate draws reproduce the Fay-Feuer and Clopper-Pearson intervals
    rng = np.random.default_rng(1)
    for w, x in (([0.0005, 0.004], [0, 3]), ([0.001, 0.01], [2, 1]), ([0.0036], [0])):
        _, lo, hi = estimate.fay_feuer(w, x)
        r = estimate.rate_draws(rng, 200_000, ff_weights=w, ff_counts=x)
        assert np.quantile(r, 0.975) == pytest.approx(hi, rel=0.02)
        assert np.quantile(r, 0.025) == pytest.approx(lo, rel=0.03, abs=1e-6)
    lo, hi = estimate.clopper_pearson(3, 300)
    r = estimate.rate_draws(rng, 200_000, 3, 300)
    assert np.quantile(r, 0.975) == pytest.approx(hi, rel=0.02) and np.quantile(r, 0.025) == pytest.approx(lo, rel=0.03)


def test_defect_refuses_figures_near_study_e():
    """New 2 / 12: rounded Study E figures, a source citing Study E, or a file measured for another outcome are
    refused for the metadata labels."""
    prs, sch, des, labs, audits = _report_inputs(n=800)
    rounded = {"precision": [0.59, 0.52, 0.67], "recall": [0.31, 0.24, 0.40], "source": "my own", "unit": "defects"}
    for v in (rounded, dict(rounded, recall=[0.31, 0.23, 0.42], precision=[0.7, 0.6, 0.8]),
              dict(OWN_VALIDATION, source="Study E")):
        with pytest.raises(ValueError, match="Study E"):
            report.build(des, labs, audits, outcomes=("fail",), defect_for="fail", defect_validation=v)
    with pytest.raises(ValueError, match="measured for `fail_other`"):
        report.build(des, labs, audits, outcomes=("fail",), defect_for="fail",
                     defect_validation=dict(OWN_VALIDATION, outcome="fail_other"))
    assert "In defect units" in report.build(des, labs, audits, outcomes=("fail",), defect_for="fail",
                                             defect_validation=dict(OWN_VALIDATION, outcome="fail"))


def test_pending_audits_and_zero_share_periods():
    """New 3: the equal-share bound leaves out pending audits and says so, with the worst case. New 4: a share-0
    period is left out of the anytime bound (no division by zero, no vacuous lane bound printed)."""
    import warnings
    rng = np.random.default_rng(11)
    rows = _rows_from(np.full(1500, 0.1), rng.random(1500) < 0.05, rng)
    pend = [r for r in rows if r["designated"]][-10:]
    for r in pend:
        r["fail"] = None
    av = estimate.escape_rate(rows, "fail")["anytime_valid"]
    assert av["pending"] == 10 and av["upper_if_pending_failed"] > av["upper"]
    md = report.build(rows, None, None, outcomes=("fail",))
    assert "leaves out the 10 designated PRs with no outcome yet" in md
    assert f"anytime-valid bound {1000 * av['upper_if_pending_failed']:.1f} per 1,000" in md
    # a paused period (share 0) next to an audited one
    pis = np.r_[np.zeros(500), np.full(1500, 0.1)]
    rows = _rows_from(pis, rng.random(2000) < 0.05, rng)
    for r in rows[:500]:
        r["period"] = "P0"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        e = estimate.escape_rate(rows, "fail")
    av = e["anytime_valid"]
    assert av["zero_share_prs"] == 500 and av["covered_prs"] == 1500 and av["upper"] < 0.5
    md = report.build(rows, None, None, outcomes=("fail",))
    assert "500 lane PRs in periods with share 0 are not covered" in md and "below 1000.0" not in md
    # nothing could be audited: no bound at all
    for r in rows:
        r.update(share=0.0, inclusion_prob=0.0, designated=False, fail=None)
    assert estimate.escape_rate(rows, "fail")["anytime_valid"]["upper"] is None
    assert "1000.0 (lane)" not in report.build(rows, None, None, outcomes=("fail",))


def test_audits_file_cannot_change_designations():
    """New 5 / F07c: an audit record may carry outcomes only; records for undesignated PRs are not counted."""
    prs, sch, des, labs, audits = _report_inputs(n=800)
    fails = [a for a in audits if a["audit_fail"]]
    assert fails
    for extra in ({"designated": False}, {"inclusion_prob": 0.5}, {"stratum": "probation"}, {"period": "P9"}):
        bad = [dict(a, **extra) if a in fails else a for a in audits]
        with pytest.raises(ValueError, match="designation field"):
            report.build(des, labs, bad, outcomes=("audit_fail",))
    undesignated = next(r for r in des if not r["designated"])
    more = audits + [{"key": undesignated["key"], "audited": True, "audit_fail": True}]
    e1 = estimate.escape_rate(report.merge_rows(des, labs, audits), "audit_fail")["overall"]
    e2 = estimate.escape_rate(report.merge_rows(des, labs, more), "audit_fail")["overall"]
    assert (e1["escapes"], e1["audited"]) == (e2["escapes"], e2["audited"])
    assert "1 audit records are for PRs that were not designated" in report.build(des, labs, more,
                                                                                  outcomes=("audit_fail",))


def test_verifier_catches_a_dropped_period_and_a_stripped_cap_flag():
    """New 6 / F07a: a period removed from the schedule (with its rows) is caught by --published and, between two
    kept periods, by the gap check. New 8 / F07b: the 'capped' flag is re-derived."""
    seeds = {"P1": SEED, "P2": SEED2, "P3": "33" * 32}
    d = _schedule_dict(seeds=tuple(seeds.values()), starts=("2026-01-01", "2026-01-05", "2026-01-10", "2026-01-20"))
    sch = holdout.Schedule.from_dict(d)
    pub = {p.id: p.config_hash for p in sch.periods}
    prs = _lane(400, repo="org/app", step_s=3600)
    rows = holdout.designate(prs, sch, seeds)
    assert holdout.verify_designations(rows, sch, seeds, prs=prs, published=pub) == []
    for drop in ("P2", "P3"):
        d2 = {**d, "periods": [p for p in d["periods"] if p["id"] != drop]}
        sch2 = holdout.Schedule.from_dict(d2)
        rows2 = [r for r in rows if r["period"] != drop]
        probs = holdout.verify_designations(rows2, sch2, seeds, prs=prs, published=pub)
        assert any(f"period {drop}: has a published configuration hash but is not in the schedule" in p for p in probs)
    sch2 = holdout.Schedule.from_dict({**d, "periods": [p for p in d["periods"] if p["id"] != "P2"]})
    probs = holdout.verify_designations([r for r in rows if r["period"] != "P2"], sch2, seeds, prs=prs)
    assert probs and all("in a gap between scheduled periods" in p for p in probs)
    # a binding cap: stripping 'capped' would turn an audited-stream bound into a lane bound
    sch = _schedule(share=0.2, cap=3)
    prs = _lane(100)
    rows = holdout.designate(prs, sch, {"P1": SEED})
    assert any(r.get("capped") for r in rows)
    assert holdout.verify_designations(rows, sch, {"P1": SEED}, prs=prs) == []
    stripped = [{k: v for k, v in r.items() if k != "capped"} for r in rows]
    assert any("capped" in p for p in holdout.verify_designations(stripped, sch, {"P1": SEED}, prs=prs))


def test_seeds_are_exactly_32_bytes():
    """New 7 / F10: HMAC zero-pads short keys, so S and S||00 would give the same u. Only 32-byte seeds are taken."""
    with pytest.raises(ValueError, match="exactly 32 bytes"):
        holdout.commitment(SEED + "00")
    with pytest.raises(ValueError, match="exactly 32 bytes"):
        holdout.commitment("ab" * 16)
    assert not holdout.verify_commitment(SEED + "00", holdout.commitment(SEED))
    assert len(bytes.fromhex(holdout.new_seed())) == 32


def test_renamed_repository_matched_by_repo_id(tmp_path):
    """F13: the designation file keeps the name at merge time; a verifier who lists the current name matches it by
    repo_id, and the rename is reported for checking."""
    prs = [dict(p, repo_id=111) for p in _lane(200, repo="org/app", step_s=3600)]
    sch = _schedule()
    rows = holdout.designate(prs, sch, {"P1": SEED})
    renamed = [dict(p, repo="org/app-renamed") for p in prs]
    info = {}
    assert holdout.verify_designations(rows, sch, {"P1": SEED}, prs=renamed, info=info) == []
    assert info["renamed"] == {"org/app-renamed": "org/app"}
    # a different repository id under the old name is not matched
    other = [dict(p, repo="org/app-renamed", repo_id=222) for p in prs]
    assert holdout.verify_designations(rows, sch, {"P1": SEED}, prs=other)
    # one repo_id recorded under two names is a problem
    t = [dict(r) for r in rows]
    t[0]["key"] = "org/other#" + t[0]["key"].split("#")[1]
    assert any("several names" in p for p in holdout.verify_designations(t, sch, {"P1": SEED}, prs=renamed))


def test_units_with_empty_statuses_and_no_commits():
    """F23: an empty statuses file does not claim red main; leaving out main-branch commits is stated."""
    prs = [dict(p, title="Change", author="dev", merge_commit_sha=f"{i:040x}") for i, p in enumerate(_lane(50))]
    rows = labels.label_prs(prs, commits=None, statuses=[])
    assert all(r["red_main"] is None and r["main_commits_seen"] is False for r in rows)
    sch = _schedule()
    des = holdout.designate(_lane(50), sch, {"P1": SEED})
    md = report.build(des, rows, None)
    assert "red main not computed" in md and "no main-branch commits supplied" in md
    rows = labels.label_prs(prs, commits=[{"repo": "acme/app", "sha": "f" * 40, "title": "Update", "date": None}],
                            statuses=[{"sha": f"{0:040x}", "context": "ci", "state": "success"}])
    md = report.build(des, rows, None)
    assert "red main not computed" not in md and "no main-branch commits supplied" not in md


def test_lane_rule_is_committed_and_the_printed_verify_command_works(tmp_path, monkeypatch):
    """New 10/11: the lane rule and AI reviewer list are in the configuration hash and in the report; the report
    prints a verify command built from the real inputs, which works with the verifier's own PR list. New 17: a missing
    file is a one-line error with exit 2."""
    d = _schedule_dict()
    base = {"periods": [dict(p, config_hash=None) for p in d["periods"]]}
    a = holdout.Schedule.from_dict(holdout.seal_dict({**base, "lane": {"rule": "ai_only_approved",
                                                                        "ai_reviewers": ["coderabbitai[bot]"]}}))
    b = holdout.Schedule.from_dict(holdout.seal_dict({**base, "lane": {"rule": "ai_only_approved",
                                                                        "ai_reviewers": ["CodeRabbitAI[bot]",
                                                                                         "other[bot]"]}}))
    assert a.periods[0].config_hash != b.periods[0].config_hash
    monkeypatch.chdir(tmp_path)
    sched = {"periods": [{"id": "P1", "start": "2026-01-01T00:00:00Z", "end": "2027-01-01T00:00:00Z", "share": 0.2}],
             "lane": {"rule": "ai_only_approved", "ai_reviewers": ["coderabbitai[bot]"]}}
    (tmp_path / "schedule.json").write_text(json.dumps(sched))
    assert cli_main(["commit-seed", "--period", "P1", "--seeds", "seeds.json", "--seed", SEED,
                     "--schedule", "schedule.json", "--published", "published.json"]) == 0
    prs = []
    for i, p in enumerate(_lane(300, step_s=3600)):
        who = "coderabbitai[bot]" if i % 3 else "alice"
        prs.append(dict(p, title="Change", author="Copilot", reviews=[{"user": who, "state": "APPROVED",
                                                                       "submitted_at": "2025-12-31T00:00:00Z"}]))
    (tmp_path / "prs.jsonl").write_text("".join(json.dumps(p) + "\n" for p in prs))
    (tmp_path / "verifier_prs.jsonl").write_text("".join(json.dumps(p) + "\n" for p in prs))
    assert cli_main(["designate", "--prs", "prs.jsonl", "--schedule", "schedule.json", "--seeds", "seeds.json",
                     "--out", "designations.jsonl"]) == 0
    n = sum(1 for _ in open("designations.jsonl"))
    assert n == 200                                       # the committed rule was applied without --lane-rule
    assert cli_main(["designate", "--prs", "prs.jsonl", "--schedule", "schedule.json", "--seeds", "seeds.json",
                     "--lane-rule", "no_human_approval", "--out", "x.jsonl"]) == 1
    assert cli_main(["report", "--designations", "designations.jsonl", "--schedule", "schedule.json",
                     "--seeds-revealed", "--out", "rf.md"]) == 0
    md = open("rf.md").read()
    assert "rule `ai_only_approved`" in md and "coderabbitai[bot]" in md
    cmd = re.search(r"To re-derive every designation: `python -m mainprise (designate [^`]+)`", md).group(1).split()
    assert "--prs" in cmd and cmd[cmd.index("--prs") + 1] == "verifier_prs.jsonl"
    assert cli_main(cmd) == 0
    assert cli_main(["report", "--designations", "nope.jsonl", "--out", "x.md"]) == 2
    assert cli_main(["designate", "--schedule", "nope.json", "--seeds", "seeds.json", "--verify", "x",
                     "--lane-from-file"]) == 2


def test_report_wording_and_units_of_secondary_rates():
    """New 13/15/16: approver and drift rates say they are per audited PR, not reweighted; the fixed text avoids
    'safe'; the data list names commit titles, check names and account logins."""
    prs, sch, des, labs, audits = _report_inputs(n=1500)
    for k, pr in enumerate(prs):
        pr["reviews"] = [{"user": "coderabbitai[bot]", "state": "APPROVED", "submitted_at": "2025-12-31T00:00:00Z"}]
    md = report.build(des, labs, audits, outcomes=("fail", "audit_fail"), approvers=ledger.approvers_by_pr(prs),
                      ai_reviewers={"coderabbitai[bot]"}, schedule=sch)
    assert "Per 1,000 audited PRs (not reweighted)" in md
    assert not re.search(r"\bsafe\b", md, re.I)
    for must in ("first line of main-branch commit messages", "check-run names", "account logins"):
        assert must in md
