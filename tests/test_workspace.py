import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.TestCase):
    def test_workspace_exposes_only_six_active_agent_tasks(self):
        page = (ROOT / "web" / "index.html").read_text()
        for workflow_id in [
            "quotes", "negotiation", "po", "followup", "inventory", "forecast",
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

    def test_manager_exposes_only_active_specialist_query_routes(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        for model in [
            "QuotationAnalysisRequest", "NegotiationPlanRequest",
            "PurchaseOrderDraftRequest", "FollowUpUpdateRequest",
            "InventoryUpdateRequest", "DemandForecastRequest",
        ]:
            with self.subTest(model=model):
                self.assertIn(f"@procurement_manager.on_query(model={model}", manager)
        self.assertIn("@procurement_manager.on_query(model=RFQTeamStartRequest", manager)
        self.assertNotIn("SupplierResearchRequest", manager)
        self.assertNotIn("RFQPreparationRequest", manager)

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
        values["NOVA_API_URL"] = "https://nova-api-xpv0.onrender.com"
        values["NOVA_API_TOKEN"] = "header.payload.signature"
        values["NOVA_ACCOUNTS_SESSION_SECRET"] = "s" * 48
        values["NOVA_ACCOUNTS_BOOTSTRAP_KEY"] = "b" * 32
        self.assertEqual(module.validate_environment(values), [])
        values[module.SEED_VARIABLES[1]] = values[module.SEED_VARIABLES[0]]
        self.assertTrue(any("must be unique" in error for error in module.validate_environment(values)))


    def test_bridge_publishes_events_to_platform_with_jwt(self):
        import asyncio
        from agents import api_bridge

        with mock.patch.object(api_bridge, "NOVA_API_URL", "https://nova-api-xpv0.onrender.com"), \
             mock.patch.object(api_bridge, "NOVA_API_TOKEN", "header.payload.signature"), \
             mock.patch.object(api_bridge.requests, "post") as post:
            post.return_value.raise_for_status.return_value = None
            result = asyncio.run(api_bridge.publish_agent_event(
                company_id="company-1",
                request_id="PR-1",
                rfq_id="RFQ-1",
                event_type="request_status",
                source_agent="procurement_manager",
                payload={"status": "in_progress"},
            ))

        self.assertTrue(result)
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://nova-api-xpv0.onrender.com/agent-service/events")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer header.payload.signature")
        self.assertEqual(kwargs["json"]["company_id"], "company-1")
        self.assertEqual(kwargs["json"]["request_id"], "PR-1")

    def test_bridge_does_not_publish_without_jwt(self):
        import asyncio
        from agents import api_bridge

        with mock.patch.object(api_bridge, "NOVA_API_TOKEN", ""):
            result = asyncio.run(api_bridge.publish_agent_event(
                company_id="company-1",
                request_id="PR-1",
                rfq_id="RFQ-1",
                event_type="request_status",
                source_agent="procurement_manager",
                payload={"status": "in_progress"},
            ))
        self.assertFalse(result)


    def test_workspace_selects_platform_company_and_reports_event_persistence(self):
        page = (ROOT / "web" / "index.html").read_text()
        self.assertIn('fetch("/api/platform/companies"', page)
        self.assertIn('data.company_id=companyId', page)
        self.assertIn('result.platform_event_status', page)
        self.assertIn('id="platformCompany"', page)

    def test_platform_company_lookup_uses_server_side_jwt(self):
        from agents import api_bridge
        with mock.patch.object(api_bridge, "NOVA_API_URL", "https://nova-api-xpv0.onrender.com"), \
             mock.patch.object(api_bridge, "NOVA_API_TOKEN", "header.payload.signature"), \
             mock.patch.object(api_bridge.requests, "get") as get:
            get.return_value.json.return_value = [
                {"id": "company-1", "name": "NOVA UAE", "country": "AE", "currency": "AED", "private": "ignored"}
            ]
            get.return_value.raise_for_status.return_value = None
            companies = api_bridge._get_platform_companies()
        self.assertEqual(companies, [
            {"id": "company-1", "name": "NOVA UAE", "country": "AE", "currency": "AED"}
        ])
        args, kwargs = get.call_args
        self.assertEqual(args[0], "https://nova-api-xpv0.onrender.com/agent-service/companies")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer header.payload.signature")

    def test_agent_task_requires_company_membership_before_processing(self):
        from fastapi import HTTPException
        from agents import api_bridge
        with mock.patch.object(api_bridge, "_get_platform_companies", return_value=[{"id": "company-1"}]):
            api_bridge._require_platform_company("company-1")
            with self.assertRaises(HTTPException) as error:
                api_bridge._require_platform_company("company-2")
        self.assertEqual(error.exception.status_code, 403)

    def test_agent_task_payload_requires_company_id_for_platform_event(self):
        bridge = (ROOT / "agents" / "api_bridge.py").read_text()
        self.assertIn('company_id = str(payload.get("company_id", "")).strip()', bridge)
        self.assertIn('raise ValueError("company_id is required for platform event tracking")', bridge)

    def test_purchase_order_query_is_hard_blocked_from_release(self):
        manager = (ROOT / "agents" / "procurement_manager.py").read_text()
        self.assertIn("response.approval_required = True", manager)
        self.assertIn("response.release_allowed = False", manager)


if __name__ == "__main__":
    unittest.main()
