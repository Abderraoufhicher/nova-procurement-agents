from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_accounting_audit_uses_the_existing_single_asi_one_agent():
    source = _source("agents/api_bridge.py")
    assert 'payload={"model": "asi1"' in source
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
    assert "not separately registered" in docs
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
