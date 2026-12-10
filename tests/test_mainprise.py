"""Tests for the Mainprise prototype (no network, no research data)."""
import json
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


def _schedule(share=0.1, cap=None, probation=None, seeds=(SEED,), starts=("2026-01-01", "2027-01-01")):
    periods = []
    for i, s in enumerate(seeds):
        periods.append({"id": f"P{i + 1}", "start": f"{starts[i]}T00:00:00Z", "end": f"{starts[i + 1]}T00:00:00Z",
                        "share": share if not isinstance(share, (list, tuple)) else share[i],
                        "commitment": holdout.commitment(s), "cap": cap})
    return holdout.Schedule.from_dict({"periods": periods, "probation": probation})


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
    d = estimate.defect_units(17, 10000)
    assert d["rate"] == pytest.approx(0.0017 * 0.59 / 0.31)
    assert d["lo"] < d["rate"] < d["hi"] and "ASSUMPTION" in d["assumption"]
    c = estimate.lane_vs_control([{"fail": i < 30} for i in range(1000)], [{"fail": i < 10} for i in range(1000)])
    assert c["difference"]["rate"] == pytest.approx(0.02) and c["difference"]["lo"] > 0
    rows = [{"key": f"o/r#{i}", "designated": True, "fail": i % 4 == 0, "period": "P", "lane_at": "x"} for i in range(40)]
    appr = {f"o/r#{i}": (["coderabbitai[bot]"] if i % 2 else ["alice"]) for i in range(40)}
    pa = estimate.per_approver(rows, appr, "fail", ai_reviewers={"coderabbitai[bot]"})
    assert {a["approver"]: a["escapes"] for a in pa} == {estimate.HUMANS: 10, "coderabbitai[bot]": 0}
    pa = estimate.per_approver(rows, appr, "fail", ai_reviewers={"coderabbitai[bot]"}, pool_humans=False)
    assert {a["approver"]: a["escapes"] for a in pa} == {"alice": 10, "coderabbitai[bot]": 0}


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
    assert L["merges"] == {"human_approved": 1, "ai_only_approved": 1, "ai_reviewed_no_approval": 1, "no_review": 0}
    assert L["ai_only_merge_share"] == pytest.approx(1 / 3)
    acc = {a["account"]: a for a in L["accounts"]}
    assert acc["coderabbitai[bot]"]["ai_reviewer"] and acc["coderabbitai[bot]"]["sole_approver_merges"] == 1
    assert not acc["alice"]["ai_reviewer"]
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


def test_report_never_says_certif():
    prs, sch, des, labs, audits = _report_inputs()
    for k, pr in enumerate(prs):
        pr["reviews"] = [{"user": "coderabbitai[bot]" if k % 3 else "alice", "state": "APPROVED",
                          "submitted_at": "2025-12-31T00:00:00Z"}]
    md = report.build(des, labs, audits, outcomes=("fail", "audit_fail"),
                      lane_name="Certified lane of CertifyCo", schedule=sch, seeds_revealed=True,
                      as_of="2027-02-01", banner="A certified banner.\nSecond line.",
                      approvers=ledger.approvers_by_pr(prs), ai_reviewers={"coderabbitai[bot]"},
                      ledger=ledger.build_ledger(prs), control_rows=[{"fail": i < 5} for i in range(500)],
                      notes=["certification is not offered"])
    assert "certif" not in md.lower()
    for must in ("per 1,000", "label units", "Clopper-Pearson", "Anytime-valid", "precision 0.59", "recall 0.31",
                 "What this report cannot claim", "Drift", "ASSUMPTION", "audit units"):
        assert must in md, must
    with pytest.raises(ValueError):
        report._guard("this lane is certified")


def test_cli_end_to_end(tmp_path):
    prs, sch, des, labs, audits = _report_inputs(n=800)
    sched = {"periods": [{"id": "P1", "start": "2026-01-01T00:00:00Z", "end": "2027-01-01T00:00:00Z", "share": 0.1}]}
    (tmp_path / "schedule.json").write_text(json.dumps(sched))
    assert cli_main(["commit-seed", "--period", "P1", "--seeds", str(tmp_path / "seeds.json"), "--seed", SEED,
                     "--schedule", str(tmp_path / "schedule.json")]) == 0
    assert json.loads((tmp_path / "schedule.json").read_text())["periods"][0]["commitment"] == holdout.commitment(SEED)
    with open(tmp_path / "prs.jsonl", "w") as f:
        for p in prs:
            f.write(json.dumps(dict(p, title="Change", author="Copilot")) + "\n")
    assert cli_main(["designate", "--prs", str(tmp_path / "prs.jsonl"), "--schedule", str(tmp_path / "schedule.json"),
                     "--seeds", str(tmp_path / "seeds.json"), "--out", str(tmp_path / "des.jsonl")]) == 0
    assert cli_main(["designate", "--schedule", str(tmp_path / "schedule.json"), "--seeds", str(tmp_path / "seeds.json"),
                     "--verify", str(tmp_path / "des.jsonl")]) == 0
    (tmp_path / "bad.json").write_text(json.dumps({"P1": SEED2}))
    assert cli_main(["designate", "--schedule", str(tmp_path / "schedule.json"), "--seeds", str(tmp_path / "bad.json"),
                     "--verify", str(tmp_path / "des.jsonl")]) == 1
    assert cli_main(["label", "--prs", str(tmp_path / "prs.jsonl"), "--out", str(tmp_path / "lab.jsonl"),
                     "--as-of", "2027-03-01"]) == 0
    assert cli_main(["ledger", "--prs", str(tmp_path / "prs.jsonl"), "--out", str(tmp_path / "ledger.json")]) == 0
    with open(tmp_path / "aud.jsonl", "w") as f:
        for a in audits:
            f.write(json.dumps(a) + "\n")
    assert cli_main(["report", "--designations", str(tmp_path / "des.jsonl"), "--labels", str(tmp_path / "lab.jsonl"),
                     "--audits", str(tmp_path / "aud.jsonl"), "--schedule", str(tmp_path / "schedule.json"),
                     "--ledger", str(tmp_path / "ledger.json"), "--out", str(tmp_path / "rf.md")]) == 0
    md = (tmp_path / "rf.md").read_text()
    assert "Running Fix" in md and "certif" not in md.lower()
