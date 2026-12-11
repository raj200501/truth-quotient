"""Human identities require an explicit local export; bot attribution is retained."""
import copy
import json

from mainprise import ledger
from mainprise.cli import main


def _prs():
    def review(user, state="APPROVED", user_type="User"):
        return {"user": user, "state": state, "user_type": user_type,
                "submitted_at": "2026-01-01T00:00:00Z"}
    return [
        {"repo": "demo/app", "number": 1, "merged_at": "2026-01-02T00:00:00Z",
         "reviews": [review("alice"), review("bob")]},
        {"repo": "demo/app", "number": 2, "merged_at": "2026-01-02T00:00:00Z",
         "reviews": [review("alice", "COMMENTED"), review("coderabbitai[bot]", user_type="Bot")]},
        {"repo": "demo/app", "number": 3, "merged_at": "2026-01-02T00:00:00Z",
         "reviews": [review("build-service", user_type="Bot")]},
    ]


def test_default_ledger_pools_humans_without_double_counting_prs():
    prs = _prs()
    original = copy.deepcopy(prs)
    result = ledger.build_ledger(prs)
    encoded = json.dumps(result)
    assert "alice" not in encoded and "bob" not in encoded
    accounts = {a["account"]: a for a in result["accounts"]}
    humans = accounts[ledger.HUMAN_POOL]
    assert humans["reviews"] == 3 and humans["approvals"] == 2 and humans["commented"] == 1
    assert humans["prs_reviewed"] == 2 and humans["approved_merged_prs"] == 1
    assert humans["sole_approver_merges"] == 0  # two original humans approved PR 1
    assert accounts["coderabbitai[bot]"]["sole_approver_merges"] == 1
    assert accounts["build-service"]["kind"] == "other_bot"
    assert result["unlisted_bot_approvers"] == {"build-service": 1}
    assert result["human_account_mode"] == "pooled"
    assert prs == original


def test_explicit_identity_export_keeps_classification_and_totals():
    pooled = ledger.build_ledger(_prs())
    explicit = ledger.build_ledger(_prs(), include_human_accounts=True)
    assert {a["account"] for a in explicit["accounts"]} == {
        "alice", "bob", "coderabbitai[bot]", "build-service"}
    for field in ("merges", "ai_only_merge_share", "no_human_approval_merge_share"):
        assert pooled[field] == explicit[field]


def test_cli_refuses_identity_map_before_writing_any_output(tmp_path):
    source = tmp_path / "prs.jsonl"
    source.write_text("".join(json.dumps(p) + "\n" for p in _prs()))
    target, mapping = tmp_path / "ledger.json", tmp_path / "approvers.json"
    args = ["ledger", "--prs", str(source), "--out", str(target), "--approvers", str(mapping)]
    assert main(args) == 2
    assert not target.exists() and not mapping.exists()
    assert main(args + ["--include-human-accounts"]) == 0
    assert "alice" in mapping.read_text()
    assert json.loads(target.read_text())["human_account_mode"] == "individual (explicit opt-in)"


def test_cli_default_ledger_has_no_individual_human_logins(tmp_path):
    source, target = tmp_path / "prs.jsonl", tmp_path / "ledger.json"
    source.write_text("".join(json.dumps(p) + "\n" for p in _prs()))
    assert main(["ledger", "--prs", str(source), "--out", str(target)]) == 0
    result = target.read_text()
    assert "alice" not in result and "bob" not in result
    assert "coderabbitai[bot]" in result and "build-service" in result
