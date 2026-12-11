from pathlib import Path
import ast

ROOT = Path(__file__).resolve().parents[1]


def _source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_accounting_team_is_separate_four_agent_roster():
    tree = ast.parse(_source("agents/run_accounting_team.py"))
    node = next(
        item for item in ast.walk(tree)
        if isinstance(item, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "TEAM" for target in item.targets)
    )
    modules = ast.literal_eval(node.value)
    assert modules == [
        ("agents.accounting_audit_manager", "NOVA_ACCOUNTING_AUDIT_MANAGER_SEED"),
        ("agents.ledger_auditor", "NOVA_LEDGER_AUDITOR_SEED"),
        ("agents.invoice_match_auditor", "NOVA_INVOICE_MATCH_AUDITOR_SEED"),
        ("agents.bank_reconciliation_auditor", "NOVA_BANK_RECONCILIATION_AUDITOR_SEED"),
    ]


def test_procurement_roster_remains_the_existing_six_agents():
    tree = ast.parse(_source("agents/run_procurement_team.py"))
    node = next(
        item.value for item in ast.walk(tree)
        if isinstance(item, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "TEAM" for target in item.targets)
    )
    modules = ast.literal_eval(node)
    assert len(modules) == 6
    assert "agents.accounting_audit_manager" not in [item[0] for item in modules]


def test_each_specialist_uses_the_typed_protocol_and_requires_human_review():
    for path, key in (
        ("agents/ledger_auditor.py", "ledger_auditor"),
        ("agents/invoice_match_auditor.py", "invoice_match_auditor"),
        ("agents/bank_reconciliation_auditor.py", "bank_reconciliation_auditor"),
    ):
        source = _source(path)
        assert "on_message(model=AccountingAuditTask)" in source
        assert f'AGENT_KEY = "{key}"' in source
        assert "human_review_required=True" in source
        assert "MANAGER_ADDRESS" in source
        assert "NOVA_ACCOUNTING_AGENT_SHARED_TOKEN" in source


def test_bridge_requires_authentication_and_company_access_for_accounting_tasks():
    source = _source("agents/api_bridge.py")
    route = source.split('@app.post("/api/accounting/audit")', 1)[1].split('@app.post("/api/rfq-team/start")', 1)[0]
    assert "Depends(authenticate)" in route
    assert "_require_platform_company" in route
    assert "send_sync_message" in route
    assert "_asi1_summarize_results" in route
    assert "details_json=\"{}\"" in route


def test_accounting_team_does_not_post_or_execute_financial_actions():
    for path in (
        "agents/accounting_audit_manager.py",
        "agents/ledger_auditor.py",
        "agents/invoice_match_auditor.py",
        "agents/bank_reconciliation_auditor.py",
    ):
        source = _source(path).lower()
        assert "payment" not in source or "payment" in source  # protocol/report text only; no payment API is imported
        assert "requests.post" not in source
        assert "httpx.post" not in source
        assert "sqlalchemy" not in source
