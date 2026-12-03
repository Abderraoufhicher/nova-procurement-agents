import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.TestCase):
    def test_workspace_has_all_eight_workflow_templates(self):
        page = (ROOT / "web" / "index.html").read_text()
        for workflow_id in [
            "supplier", "quotes", "rfq", "negotiation",
            "po", "followup", "inventory", "forecast",
        ]:
            with self.subTest(workflow_id=workflow_id):
                self.assertIn('id:"' + workflow_id + '"', page)

    def test_workspace_uses_bearer_auth_without_persisting_token(self):
        page = (ROOT / "web" / "index.html").read_text()
        self.assertIn('Authorization":"Bearer "+token', page)
        self.assertIn('type="password"', page)
        self.assertNotIn("localStorage", page)
        self.assertNotIn("sessionStorage", page)

    def test_workspace_calls_same_origin_bridge(self):
        page = (ROOT / "web" / "index.html").read_text()
        self.assertIn('fetch("/api/tasks/"', page)

    def test_bridge_requires_strong_token_and_manager_address(self):
        bridge = (ROOT / "agents" / "api_bridge.py").read_text()
        self.assertIn("len(API_TOKEN) < 32", bridge)
        self.assertIn("hmac.compare_digest", bridge)
        self.assertIn("NOVA_PROCUREMENT_MANAGER_ADDRESS", bridge)
        self.assertIn("MAX_BODY_BYTES", bridge)
        self.assertIn("RATE_LIMIT", bridge)

    def test_manager_exposes_all_eight_query_routes(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        for model in [
            "SupplierResearchRequest", "QuotationAnalysisRequest",
            "RFQPreparationRequest", "NegotiationPlanRequest",
            "PurchaseOrderDraftRequest", "FollowUpUpdateRequest",
            "InventoryUpdateRequest", "DemandForecastRequest",
        ]:
            with self.subTest(model=model):
                self.assertIn(f"@procurement_manager.on_query(model={model}", manager)

    def test_audit_log_persists_metadata_without_payload_or_secrets(self):
        import sqlite3
        import tempfile
        from agents.audit_log import record_api_event
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "audit.sqlite3"
            with mock.patch.dict("os.environ", {"NOVA_AUDIT_DB_PATH": str(db)}):
                self.assertTrue(record_api_event("rfq", "REQ-1", "127.0.0.1", "completed", 200, 12))
            with sqlite3.connect(db) as connection:
                columns = [row[1] for row in connection.execute("PRAGMA table_info(api_events)")]
                row = connection.execute("SELECT task, request_id, outcome FROM api_events").fetchone()
            self.assertEqual(row, ("rfq", "REQ-1", "completed"))
            self.assertNotIn("payload", columns)
            self.assertNotIn("token", columns)

    def test_environment_checker_rejects_missing_and_duplicate_seeds(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_env", ROOT / "scripts" / "check_env.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(module.validate_environment({}))
        values = {}
        for name in module.SEED_VARIABLES + ["NOVA_SMOKE_TEST_SEED"]:
            values[name] = "unique-secret-" + name
        for name in module.ADDRESS_VARIABLES:
            values[name] = "agent1" + name.lower().replace("_", "")
        values["NOVA_BRIDGE_API_TOKEN"] = "x" * 40
        values["NOVA_ACCOUNTS_SESSION_SECRET"] = "s" * 48
        values["NOVA_ACCOUNTS_BOOTSTRAP_KEY"] = "b" * 32
        self.assertEqual(module.validate_environment(values), [])
        values[module.SEED_VARIABLES[1]] = values[module.SEED_VARIABLES[0]]
        self.assertTrue(any("must be unique" in error for error in module.validate_environment(values)))

    def test_supplier_search_leads_are_marked_unverified_and_sourced(self):
        protocol = (ROOT / "agents" / "procurement_protocol.py").read_text()
        supplier = (ROOT / "agents" / "supplier_research.py").read_text()
        self.assertIn('verification_status: str = "unverified"', protocol)
        self.assertIn('source_url: str = ""', protocol)
        self.assertIn('"unverified_search_lead"', supplier)
        self.assertIn('"retrieved_at"', supplier)
        self.assertIn("No supplier was invented", supplier)

    def test_purchase_order_query_is_hard_blocked_from_release(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        self.assertIn("response.approval_required = True", manager)
        self.assertIn("response.release_allowed = False", manager)


if __name__ == "__main__":
    unittest.main()
