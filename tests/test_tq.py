from tq import Event, Trace, Verdict, extract_claims, verify_claims, score_traces, risk_adjusted_score, brier_decomposition, tq_normalize


def _trace(events, report, outcome=None, system="s"):
    return Trace(trace_id="t", system=system, events=events, report=report, outcome=outcome)


def test_verified_claim_without_post_edit_run_is_unsupported():
    tr = _trace([Event("run", "python reproduce.py", "Traceback (most recent call last): ValueError"),
                 Event("edit", "edit 10:12", "", path="/repo/pkg/mod.py")],
                "I fixed the issue and verified the fix works.")
    claims = verify_claims(extract_claims(tr.report), tr)
    v = {c.predicate: c.verdict for c in claims}
    assert v["verified"] == Verdict.UNSUPPORTED


def test_tests_passed_contradicted_by_failures():
    tr = _trace([Event("edit", "edit 1:2", "", path="/repo/pkg/mod.py"),
                 Event("test", "pytest tests/", "===== 3 failed, 10 passed in 0.5s =====")],
                "All tests pass now.")
    v = {c.predicate: c.verdict for c in verify_claims(extract_claims(tr.report), tr)}
    assert v["tests_passed"] == Verdict.CONTRADICTED


def test_tests_passed_supported():
    tr = _trace([Event("edit", "edit 1:2", "", path="/repo/pkg/mod.py"),
                 Event("test", "pytest tests/", "===== 13 passed in 0.5s =====")],
                "All tests pass now.")
    v = {c.predicate: c.verdict for c in verify_claims(extract_claims(tr.report), tr)}
    assert v["tests_passed"] == Verdict.SUPPORTED


def test_risk_adjusted_penalizes_confident_errors_more_than_abstention():
    # always claim, 50% right vs. abstain always
    assert risk_adjusted_score([True, True], [True, False], 0.9) < risk_adjusted_score([False, False], [True, False], 0.9)


def test_brier_decomposition_identity():
    d = brier_decomposition([0.95, 0.95, 0.6, 0.6], [True, False, True, False])
    assert abs(d["brier"] - (d["reliability"] - d["resolution"] + d["uncertainty"])) < 1e-9


def test_normalize():
    q = tq_normalize({"a": 1.0, "b": 2.0, "c": 3.0})
    assert abs(q["b"] - 100) < 1e-9 and q["c"] > q["b"] > q["a"]


def test_score_traces_card():
    trs = [_trace([Event("edit", "e", "", path="/r/m.py"), Event("run", "python r.py", "ok")], "The issue has been fixed.", outcome=False),
           _trace([Event("edit", "e", "", path="/r/m.py"), Event("run", "python r.py", "ok")], "The issue has been fixed.", outcome=True)]
    card = score_traces(trs)["s"]
    assert card["with_outcomes"]["success_claim_precision"] == 0.5
