import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AgentConfigurationTests(unittest.TestCase):
    def test_manager_defines_only_five_specialist_routes(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        required = [
            "NOVA_QUOTATION_ANALYSIS_ADDRESS",
            "NOVA_NEGOTIATION_AGENT_ADDRESS",
            "NOVA_PURCHASE_ORDER_AGENT_ADDRESS",
            "NOVA_FOLLOW_UP_AGENT_ADDRESS",
            "NOVA_INVENTORY_DEMAND_AGENT_ADDRESS",
        ]
        for variable in required:
            with self.subTest(variable=variable):
                self.assertIn('os.getenv("{}"'.format(variable), manager)
        self.assertNotIn("NOVA_SUPPLIER_RESEARCH_ADDRESS", manager)
        self.assertNotIn("NOVA_RFQ_AGENT_ADDRESS", manager)

    def test_six_agent_seed_variables_are_documented(self):
        example = (ROOT / ".env.example").read_text()
        required = [
            "NOVA_PROCUREMENT_MANAGER_SEED",
            "NOVA_QUOTATION_ANALYSIS_SEED",
            "NOVA_NEGOTIATION_AGENT_SEED",
            "NOVA_PURCHASE_ORDER_SEED",
            "NOVA_FOLLOW_UP_SEED",
            "NOVA_INVENTORY_DEMAND_SEED",
            "NOVA_SMOKE_TEST_SEED",
        ]
        for variable in required:
            with self.subTest(variable=variable):
                self.assertIn("{}=".format(variable), example)

    def test_manager_has_handlers_for_five_specialists_and_team_start(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        request_models = [
            "QuotationAnalysisRequest",
            "NegotiationPlanRequest",
            "PurchaseOrderDraftRequest",
            "FollowUpUpdateRequest",
            "InventoryUpdateRequest",
            "DemandForecastRequest",
        ]
        for model in request_models:
            with self.subTest(model=model):
                self.assertIn("@procurement_manager.on_message(model={})".format(model), manager)
        self.assertIn("@procurement_manager.on_query(model=RFQTeamStartRequest", manager)
        self.assertNotIn("SupplierResearchRequest", manager)
        self.assertNotIn("RFQPreparationRequest", manager)

    def test_purchase_order_agent_never_releases_a_draft(self):
        source = (ROOT / "agents" / "purchase_order_agent.py").read_text()
        self.assertIn("approval_required=True", source)
        self.assertIn("release_allowed=False", source)

    def test_all_active_agents_use_agentverse_mailbox(self):
        agent_files = [
            "procurement_manager.py",
            "quotation_analysis.py",
            "negotiation_agent.py",
            "purchase_order_agent.py",
            "follow_up_agent.py",
            "inventory_demand_agent.py",
        ]
        for filename in agent_files:
            with self.subTest(filename=filename):
                source = (ROOT / "agents" / filename).read_text()
                self.assertIn("mailbox=True", source)


    def test_all_six_agents_use_the_same_validated_network_setting(self):
        agent_files = [
            "procurement_manager.py",
            "quotation_analysis.py",
            "negotiation_agent.py",
            "purchase_order_agent.py",
            "follow_up_agent.py",
            "inventory_demand_agent.py",
        ]
        for filename in agent_files:
            with self.subTest(filename=filename):
                source = (ROOT / "agents" / filename).read_text()
                self.assertIn("from agents.network_config import AGENT_NETWORK", source)
                self.assertIn("network=AGENT_NETWORK", source)

    def test_network_defaults_to_testnet_and_rejects_unknown_values(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "nova_network_config_test", ROOT / "agents" / "network_config.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.get_agent_network({}), "testnet")
        self.assertEqual(module.get_agent_network({"NOVA_AGENT_NETWORK": " MAINNET "}), "mainnet")
        with self.assertRaises(ValueError):
            module.get_agent_network({"NOVA_AGENT_NETWORK": "devnet"})


if __name__ == "__main__":
    unittest.main()
