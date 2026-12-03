import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AgentConfigurationTests(unittest.TestCase):
    def test_manager_defines_all_specialist_routes(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        required = [
            "NOVA_SUPPLIER_RESEARCH_ADDRESS",
            "NOVA_QUOTATION_ANALYSIS_ADDRESS",
            "NOVA_RFQ_AGENT_ADDRESS",
            "NOVA_NEGOTIATION_AGENT_ADDRESS",
            "NOVA_PURCHASE_ORDER_AGENT_ADDRESS",
            "NOVA_FOLLOW_UP_AGENT_ADDRESS",
            "NOVA_INVENTORY_AGENT_ADDRESS",
            "NOVA_DEMAND_FORECAST_AGENT_ADDRESS",
        ]
        for variable in required:
            with self.subTest(variable=variable):
                self.assertIn(f'os.getenv("{variable}"', manager)

    def test_all_agent_seed_variables_are_documented(self):
        example = (ROOT / ".env.example").read_text()
        required = [
            "NOVA_PROCUREMENT_MANAGER_SEED",
            "NOVA_SUPPLIER_RESEARCH_SEED",
            "NOVA_QUOTATION_ANALYSIS_SEED",
            "NOVA_RFQ_AGENT_SEED",
            "NOVA_NEGOTIATION_AGENT_SEED",
            "NOVA_PURCHASE_ORDER_SEED",
            "NOVA_FOLLOW_UP_SEED",
            "NOVA_INVENTORY_SEED",
            "NOVA_DEMAND_FORECAST_SEED",
            "NOVA_SMOKE_TEST_SEED",
        ]
        for variable in required:
            with self.subTest(variable=variable):
                self.assertIn(f"{variable}=", example)

    def test_manager_has_handlers_for_all_specialist_requests(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        request_models = [
            "SupplierResearchRequest",
            "QuotationAnalysisRequest",
            "RFQPreparationRequest",
            "NegotiationPlanRequest",
            "PurchaseOrderDraftRequest",
            "FollowUpUpdateRequest",
            "InventoryUpdateRequest",
            "DemandForecastRequest",
        ]
        for model in request_models:
            with self.subTest(model=model):
                self.assertIn(f"@procurement_manager.on_message(model={model})", manager)

    def test_purchase_order_agent_never_releases_a_draft(self):
        source = (ROOT / "agents" / "purchase_order_agent.py").read_text()
        self.assertIn("approval_required=True", source)
        self.assertIn("release_allowed=False", source)

    def test_all_agents_use_agentverse_mailbox(self):
        agent_files = [
            "procurement_manager.py",
            "supplier_research.py",
            "quotation_analysis.py",
            "rfq_agent.py",
            "negotiation_agent.py",
            "purchase_order_agent.py",
            "follow_up_agent.py",
            "inventory_agent.py",
            "demand_forecast_agent.py",
            "smoke_test_client.py",
        ]
        for filename in agent_files:
            with self.subTest(filename=filename):
                source = (ROOT / "agents" / filename).read_text()
                self.assertIn("mailbox=True", source)


if __name__ == "__main__":
    unittest.main()
