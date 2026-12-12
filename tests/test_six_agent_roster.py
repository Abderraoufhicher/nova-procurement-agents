from pathlib import Path
import ast


ROOT = Path(__file__).resolve().parents[1]


def test_active_team_has_exactly_six_agents():
    source = (ROOT / "agents/run_procurement_team.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    team = next(node.value for node in ast.walk(tree) if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TEAM" for t in node.targets))
    modules = ast.literal_eval(team)
    assert modules == [
        ("agents.procurement_manager", "NOVA_PROCUREMENT_MANAGER_SEED"),
        ("agents.quotation_analysis", "NOVA_QUOTATION_ANALYSIS_SEED"),
        ("agents.negotiation_agent", "NOVA_NEGOTIATION_AGENT_SEED"),
        ("agents.purchase_order_agent", "NOVA_PURCHASE_ORDER_SEED"),
        ("agents.follow_up_agent", "NOVA_FOLLOW_UP_SEED"),
        ("agents.inventory_demand_agent", "NOVA_INVENTORY_DEMAND_SEED"),
    ]
    assert len(modules) == 6
    assert not any("supplier_research" in item or "rfq_agent" in item for item in modules)


def test_public_bridge_excludes_supplier_research_and_rfq_management():
    source = (ROOT / "agents/api_bridge.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    task_assign = next(node.value for node in ast.walk(tree) if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TASK_MODELS" for t in node.targets))
    tasks = {ast.literal_eval(key) for key in task_assign.keys}
    assert tasks == {"quotes", "negotiation", "po", "followup", "inventory", "forecast"}
    assert "supplier" not in tasks
    assert "rfq" not in tasks


def test_combined_inventory_forecast_agent_handles_both_protocols():
    source = (ROOT / "agents/inventory_demand_agent.py").read_text(encoding="utf-8")
    assert "on_message(model=InventoryUpdateRequest)" in source
    assert "on_message(model=DemandForecastRequest)" in source
