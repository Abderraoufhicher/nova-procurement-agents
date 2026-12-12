import json

import pytest
from fastapi import HTTPException

from agents import api_bridge
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_accounting_audit_uses_the_existing_single_asi_one_agent():
    source = _source("agents/api_bridge.py")
    assert '"model": "asi1"' in source
    assert "response_format" in source
    assert "def _asi1_accounting_assess" in source
    assert "send_sync_message" not in source[source.index("def _asi1_accounting_assess"):source.index('@app.post("/api/rfq-team/start")')]
    assert "NOVA_ACCOUNTING_AUDIT_MANAGER_ADDRESS" not in source
    assert "NOVA_ACCOUNTING_AGENT_SHARED_TOKEN" not in source


def test_accounting_routes_validate_company_and_bridge_authentication():
    source = _source("agents/api_bridge.py")
    start = source.index('@app.post("/api/accounting/audit")')
    end = source.index('@app.post("/api/rfq-team/start")')
    routes = source[start:end]
    assert routes.count("Depends(authenticate)") == 2
    assert routes.count("_require_platform_company") == 2
    assert "/api/accounting/audit/assess" in routes


def test_accounting_specialist_roles_are_logical_roles_not_uagents():
    source = _source("agents/api_bridge.py")
    for role in (
        "ledger_auditor", "invoice_match_auditor",
        "bank_reconciliation_auditor", "tax_auditor",
    ):
        assert role in source
    assert '"management_summary"' in source
    docs = _source("docs/ACCOUNTING_AUDIT_AGENTS.md")
    assert "Accounting Audit Manager" in docs
    assert "Tax Auditor role" in docs
    assert "None of these roles is separately registered" in docs
    assert "No additional Agentverse identities" in docs


def test_accounting_assessments_preserve_human_review_and_no_write_actions():
    source = _source("agents/api_bridge.py")
    helper = source[source.index("def _asi1_accounting_assess"):source.index('@app.post("/api/accounting/audit")')]
    assert "human_review_required" in helper
    assert "Do not post/reverse journals" in helper
    assert "finding_id" in helper
    assert "agent_key" in helper


def test_render_has_no_separate_accounting_worker_or_secrets():
    render = _source("render.yaml")
    assert "nova-accounting-audit-agents" not in render
    assert "NOVA_ACCOUNTING_AUDIT_MANAGER_SEED" not in render
    assert "NOVA_ACCOUNTING_AGENT_SHARED_TOKEN" not in render
    assert "ASI_ONE_API_KEY" in render



def test_shared_asi_one_returns_four_safe_specialist_results_and_manager_summary(monkeypatch):
    findings = [
        {
            "finding_id": "finding-" + role,
            "agent_key": role,
            "rule_code": "TEST_" + role.upper(),
            "severity": "high",
            "title": "Verified test finding",
            "description": "A deterministic NOVA check identified this test condition.",
            "recommendation": "Review the supporting source record.",
            "source_type": "test",
            "source_id": "source-1",
        }
        for role in (
            "ledger_auditor", "invoice_match_auditor",
            "bank_reconciliation_auditor", "tax_auditor",
        )
    ]
    parsed = {
        "assessments": [
            {
                "finding_id": item["finding_id"],
                "agent_key": item["agent_key"],
                "status": "review_ready",
                "summary": "Evidence-based explanation",
                "next_action": "Human reviewer checks the source.",
                "confidence": 0.9,
                "human_review_required": True,
            }
            for item in findings
        ],
        "management_summary": "Four specialist reports require human review.",
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(parsed)}}]}

    captured = {}

    def fake_post(*, payload, timeout):
        captured["payload"] = payload
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    monkeypatch.setattr(api_bridge, "_asi1_post", fake_post)

    result = api_bridge._asi1_accounting_assess("company-test", "request-test", findings, "en")

    assert result["status"] == "completed"
    assert result["management_summary"] == parsed["management_summary"]
    assert {item["agent_key"] for item in result["assessments"]} == {
        "ledger_auditor", "invoice_match_auditor",
        "bank_reconciliation_auditor", "tax_auditor",
    }
    assert all(item["human_review_required"] is True for item in result["assessments"])
    assert all(item["status"] == "review_ready" for item in result["assessments"])
    prompt = captured["payload"]["messages"][0]["content"]
    assert "Do not post/reverse journals" in prompt
    assert "approve invoices" in prompt


def test_shared_asi_one_marks_missing_specialist_output_as_partial(monkeypatch):
    findings = [
        {
            "finding_id": "finding-ledger",
            "agent_key": "ledger_auditor",
            "rule_code": "TEST_LEDGER",
            "description": "Verified test evidence",
            "recommendation": "Review the journal.",
        },
        {
            "finding_id": "finding-tax",
            "agent_key": "tax_auditor",
            "rule_code": "TEST_TAX",
            "description": "Verified tax evidence",
            "recommendation": "Review the invoice.",
        },
    ]
    parsed = {
        "assessments": [{
            "finding_id": "finding-ledger",
            "agent_key": "ledger_auditor",
            "status": "review_ready",
            "summary": "Ledger explanation",
            "next_action": "Check journal",
            "confidence": 0.8,
            "human_review_required": True,
        }],
        "management_summary": "One result is missing.",
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(parsed)}}]}

    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    monkeypatch.setattr(api_bridge, "_asi1_post", lambda **kwargs: FakeResponse())

    result = api_bridge._asi1_accounting_assess("company-test", "request-test", findings, "en")

    assert result["status"] == "partial"
    assert [item["status"] for item in result["assessments"]] == ["review_ready", "partial"]
    assert result["assessments"][1]["human_review_required"] is True


def test_shared_asi_one_rejects_unsupported_accounting_role(monkeypatch):
    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    with pytest.raises(HTTPException) as exc:
        api_bridge._asi1_accounting_assess(
            "company-test",
            "request-test",
            [{
                "finding_id": "finding-invalid",
                "agent_key": "procurement_manager",
                "rule_code": "TEST",
                "description": "Unsupported assignment",
            }],
            "en",
        )
    assert exc.value.status_code == 422


def test_shared_asi_one_does_not_mark_malformed_matching_output_review_ready(monkeypatch):
    finding = {
        "finding_id": "finding-ledger",
        "agent_key": "ledger_auditor",
        "rule_code": "TEST_LEDGER",
        "description": "Verified test evidence",
        "recommendation": "Review the journal.",
    }
    parsed = {
        "assessments": [{
            "finding_id": "finding-ledger",
            "agent_key": "ledger_auditor",
            # Matching identifiers without the required content/guardrails
            # must remain partial so NOVA retries rather than suppressing it.
            "summary": "",
            "next_action": "",
            "confidence": 0.9,
            "human_review_required": False,
        }],
        "management_summary": "Incomplete output.",
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(parsed)}}]}

    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    monkeypatch.setattr(api_bridge, "_asi1_post", lambda **kwargs: FakeResponse())

    result = api_bridge._asi1_accounting_assess(
        "company-test", "request-test", [finding], "en"
    )

    assert result["status"] == "partial"
    assert result["assessments"][0]["status"] == "partial"
    assert result["assessments"][0]["confidence"] == 0.0
    assert result["assessments"][0]["human_review_required"] is True

@pytest.mark.parametrize(
    "confidence",
    [None, True, "not-a-number", float("nan"), float("inf"), float("-inf"), -0.01, 1.01, 10 ** 10000],
)
def test_shared_asi_one_rejects_invalid_confidence_as_partial(monkeypatch, confidence):
    finding = {
        "finding_id": "finding-ledger",
        "agent_key": "ledger_auditor",
        "rule_code": "TEST_LEDGER",
        "description": "Verified test evidence",
        "recommendation": "Review the journal.",
    }
    parsed = {
        "assessments": [{
            "finding_id": "finding-ledger",
            "agent_key": "ledger_auditor",
            "status": "review_ready",
            "summary": "Evidence-based explanation",
            "next_action": "Human reviewer checks the source.",
            "confidence": confidence,
            "human_review_required": True,
        }],
        "management_summary": "Confidence must be validated.",
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(parsed)}}]}

    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    monkeypatch.setattr(api_bridge, "_asi1_post", lambda **kwargs: FakeResponse())

    result = api_bridge._asi1_accounting_assess(
        "company-test", "request-test", [finding], "en"
    )

    assert result["status"] == "partial"
    assert result["assessments"][0]["status"] == "partial"
    assert result["assessments"][0]["confidence"] == 0.0
    assert result["assessments"][0]["human_review_required"] is True

def test_shared_asi_one_rejects_duplicate_finding_role_input(monkeypatch):
    finding = {
        "finding_id": "finding-ledger",
        "agent_key": "ledger_auditor",
        "rule_code": "TEST_LEDGER",
        "description": "Verified test evidence",
    }
    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    with pytest.raises(HTTPException) as exc:
        api_bridge._asi1_accounting_assess(
            "company-test", "request-test", [finding, finding], "en"
        )
    assert exc.value.status_code == 422


def test_shared_asi_one_marks_duplicate_model_assessment_partial(monkeypatch):
    finding = {
        "finding_id": "finding-ledger",
        "agent_key": "ledger_auditor",
        "rule_code": "TEST_LEDGER",
        "description": "Verified test evidence",
        "recommendation": "Review the journal.",
    }
    assessment = {
        "finding_id": "finding-ledger",
        "agent_key": "ledger_auditor",
        "status": "review_ready",
        "summary": "Evidence-based explanation",
        "next_action": "Human reviewer checks the source.",
        "confidence": 0.9,
        "human_review_required": True,
    }
    parsed = {
        "assessments": [assessment, assessment],
        "management_summary": "Duplicate output.",
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(parsed)}}]}

    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    monkeypatch.setattr(api_bridge, "_asi1_post", lambda **kwargs: FakeResponse())
    result = api_bridge._asi1_accounting_assess(
        "company-test", "request-test", [finding], "en"
    )
    assert result["status"] == "partial"
    assert result["assessments"][0]["status"] == "partial"


def test_shared_asi_one_requires_management_summary_for_completed_status(monkeypatch):
    finding = {
        "finding_id": "finding-ledger",
        "agent_key": "ledger_auditor",
        "rule_code": "TEST_LEDGER",
        "description": "Verified test evidence",
        "recommendation": "Review the journal.",
    }
    parsed = {
        "assessments": [{
            "finding_id": "finding-ledger",
            "agent_key": "ledger_auditor",
            "status": "review_ready",
            "summary": "Evidence-based explanation",
            "next_action": "Human reviewer checks the source.",
            "confidence": 0.9,
            "human_review_required": True,
        }],
        "management_summary": "",
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(parsed)}}]}

    monkeypatch.setattr(api_bridge, "_asi1_api_key", lambda: "test-only-key")
    monkeypatch.setattr(api_bridge, "_asi1_post", lambda **kwargs: FakeResponse())
    result = api_bridge._asi1_accounting_assess(
        "company-test", "request-test", [finding], "en"
    )
    assert result["status"] == "partial"
    assert result["assessments"][0]["status"] == "review_ready"

