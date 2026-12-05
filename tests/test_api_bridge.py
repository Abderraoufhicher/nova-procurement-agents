import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from agents import api_bridge, accounts


class ApiBridgeTests(unittest.TestCase):
    def setUp(self):
        api_bridge._hits.clear()
        self.settings = patch.multiple(
            api_bridge,
            API_TOKEN="N" * 48,
            MANAGER_ADDRESS="agent1" + "a" * 60,
            RATE_LIMIT=30,
        )
        self.settings.start()
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.account_settings = patch.multiple(
            accounts, DATA_DIR=root, DB_PATH=root / "accounts.sqlite3",
            SESSION_SECRET="S" * 48,
        )
        self.account_settings.start()
        self.account_user = accounts.create_user("test-manager", "a-very-long-test-password", "accounts_manager")
        self.account_cookie = accounts.create_session(self.account_user)
        self.client = TestClient(api_bridge.app)

    def tearDown(self):
        self.client.close()
        self.account_settings.stop()
        self.temp.cleanup()
        self.settings.stop()
        api_bridge._hits.clear()

    def headers(self, token="N" * 48):
        return {"Authorization": f"Bearer {token}"}

    @patch.dict("os.environ", {"ASI_ONE_API_KEY": "", "ASI1_API_KEY": "alias-test-key"})
    def test_asi1_api_key_accepts_legacy_alias_when_primary_is_empty(self):
        self.assertEqual(api_bridge._asi1_api_key(), "alias-test-key")

    @patch.dict("os.environ", {"ASI_ONE_API_KEY": "primary-test-key", "ASI1_API_KEY": "alias-test-key"})
    def test_asi1_api_key_prefers_primary_variable(self):
        self.assertEqual(api_bridge._asi1_api_key(), "primary-test-key")

    @patch.dict("os.environ", {"ASI_ONE_API_KEY": "rejected-primary", "ASI1_API_KEY": "working-alias"})
    @patch("agents.api_bridge.requests.post")
    def test_asi1_post_fails_over_to_alias_after_auth_rejection(self, mock_post):
        rejected = MagicMock()
        rejected.status_code = 401
        accepted = MagicMock()
        accepted.status_code = 200
        mock_post.side_effect = [rejected, accepted]
        response = api_bridge._asi1_post(payload={"model": "asi1"}, timeout=(1, 1))
        self.assertIs(response, accepted)
        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(mock_post.call_args_list[0].kwargs["headers"]["Authorization"], "Bearer rejected-primary")
        self.assertEqual(mock_post.call_args_list[1].kwargs["headers"]["Authorization"], "Bearer working-alias")

    def test_health_is_available_without_exposing_configuration(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "ok", "service": "nova-procurement-bridge"
        })

    def test_missing_and_invalid_bearer_tokens_are_rejected(self):
        missing = self.client.post("/api/tasks/quotes", json={},)
        invalid = self.client.post(
            "/api/tasks/quotes", json={}, headers=self.headers("wrong-token")
        )
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(invalid.status_code, 401)

    def test_bridge_fails_closed_without_secret_configuration(self):
        with patch.object(api_bridge, "API_TOKEN", ""):
            response = self.client.post(
                "/api/tasks/quotes", json={}, headers=self.headers()
            )
        self.assertEqual(response.status_code, 503)

    def test_copilot_gateway_requires_bridge_auth_and_allowed_procurement_role(self):
        missing = self.client.post("/api/copilot/answer", json={})
        denied = self.client.post(
            "/api/copilot/answer",
            json={"question": "strategy", "evidence": "evidence", "language": "ar",
                  "role": "employee", "task_type": "procurement_strategy"},
            headers=self.headers(),
        )
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(denied.status_code, 403)

    def test_copilot_gateway_rejects_unsupported_language(self):
        response = self.client.post(
            "/api/copilot/answer",
            json={"question": "procurement strategy", "evidence": "verified facts",
                  "language": "bn", "role": "procurement_manager",
                  "task_type": "procurement_strategy"},
            headers=self.headers(),
        )
        self.assertEqual(response.status_code, 422)

    @patch.dict("os.environ", {"ASI_ONE_API_KEY": "test-asi-key"})
    @patch("agents.api_bridge.requests.post")
    def test_copilot_gateway_uses_asi1_and_returns_read_only_answer(self, mock_post):
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "choices": [{"message": {"content": "# Procurement Strategy\\n\\nEvidence-led plan."}}]
        }
        response = self.client.post(
            "/api/copilot/answer",
            json={"question": "Build a procurement strategy",
                  "evidence": "Active suppliers: 2; RFQs: 4.",
                  "language": "en", "role": "procurement_manager",
                  "task_type": "procurement_strategy"},
            headers=self.headers(),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["read_only"])
        self.assertEqual(response.json()["provider"], "ASI:One")
        self.assertEqual(response.json()["model"], "asi1")
        self.assertEqual(response.json()["status"], "completed")
        self.assertTrue(response.json()["request_id"])
        self.assertIn("Evidence-led plan", response.json()["answer"])
        sent = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent["model"], "asi1")
        self.assertIn("company evidence", sent["messages"][0]["content"].lower())
        self.assertIn("Active suppliers: 2", sent["messages"][1]["content"])
        self.assertEqual(sent["max_tokens"], 5000)
        prompt = sent["messages"][0]["content"].lower()
        for required in (
            "current-state diagnosis", "category and sourcing strategy",
            "total landed cost", "supplier strategy and resilience",
            "0-30, 31-60 and 61-90 day phases", "kpi framework",
            "management decisions required", "data needed to sharpen this plan",
        ):
            self.assertIn(required, prompt)
        self.assertIn("never invent", prompt)
        self.assertIn("strictly read-only", prompt)

    def test_developer_plan_is_restricted_to_development_roles(self):
        denied = self.client.post(
            "/api/copilot/answer",
            json={"question": "Add a custom asset module", "evidence": "Existing modules: HR",
                  "language": "en", "role": "employee", "task_type": "developer_plan"},
            headers=self.headers(),
        )
        self.assertEqual(denied.status_code, 403)

    @patch.dict("os.environ", {"ASI_ONE_API_KEY": "test-asi-key"})
    @patch("agents.api_bridge.requests.post")
    def test_developer_plan_uses_json_mode_and_never_requests_executable_code(self, mock_post):
        plan = {
            "summary": "Create a company-only asset register.",
            "domain": "asset_management",
            "modules": [{
                "name": "Company Assets",
                "description": "Track company-owned equipment.",
                "fields": [{
                    "key": "asset_name", "label": "Asset name", "type": "text",
                    "required": True, "options": []
                }]
            }],
            "implementation_steps": ["Review the preview", "Run tenant-isolation tests"],
            "security_controls": ["company_id scoping", "owner approval", "audit log"],
            "risks": ["Duplicate asset entries"],
            "requires_owner_approval": True,
        }
        response_body = MagicMock()
        response_body.json.return_value = {
            "choices": [{"message": {"content": __import__("json").dumps(plan)}}]
        }
        response_body.raise_for_status.return_value = None
        mock_post.return_value = response_body

        response = self.client.post(
            "/api/copilot/answer",
            json={"question": "Add an asset register to my company",
                  "evidence": "Existing modules: HR Requests",
                  "language": "en", "role": "company_admin", "task_type": "developer_plan"},
            headers=self.headers(),
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["provider"], "ASI:One")
        self.assertTrue(response.json()["read_only"])
        sent = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent["response_format"], {"type": "json_object"})
        prompt = sent["messages"][0]["content"].lower()
        self.assertIn("never produce source code", prompt)
        self.assertIn("requires_owner_approval", prompt)
        self.assertIn("another tenant", prompt)

    def test_developer_ecc_review_is_restricted_to_development_roles(self):
        denied = self.client.post(
            "/api/copilot/answer",
            json={"question": "Review this plan", "evidence": "Proposed plan",
                  "language": "en", "role": "employee", "task_type": "developer_ecc_review"},
            headers=self.headers(),
        )
        self.assertEqual(denied.status_code, 403)

    @patch.dict("os.environ", {"ASI_ONE_API_KEY": "test-asi-key"})
    @patch("agents.api_bridge.requests.post")
    def test_developer_ecc_review_uses_strict_json_review_prompt(self, mock_post):
        review = {
            "review_status": "pass",
            "summary": "The proposed plan is safely scoped.",
            "acceptance_criteria": ["Every operation is scoped to one company."],
            "test_cases": ["A different company cannot access the workspace."],
            "security_findings": ["No generated source execution is permitted."],
            "blocking_findings": [],
            "requires_owner_approval": True,
        }
        response_body = MagicMock()
        response_body.json.return_value = {
            "choices": [{"message": {"content": __import__("json").dumps(review)}}]
        }
        response_body.raise_for_status.return_value = None
        mock_post.return_value = response_body

        response = self.client.post(
            "/api/copilot/answer",
            json={"question": "Review the declarative company-only plan",
                  "evidence": "Plan: company-only custom module",
                  "language": "en", "role": "company_admin",
                  "task_type": "developer_ecc_review"},
            headers=self.headers(),
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["provider"], "ASI:One")
        self.assertEqual(response.json()["model"], "asi1")
        sent = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent["response_format"], {"type": "json_object"})
        prompt = sent["messages"][0]["content"].lower()
        self.assertIn("independent", prompt)
        self.assertIn("blocking_findings", prompt)
        self.assertIn("not permission to execute", prompt)

    def test_unknown_task_and_invalid_payload_are_rejected_before_agent_query(self):
        unknown = self.client.post(
            "/api/tasks/not-a-task", json={}, headers=self.headers()
        )
        invalid = self.client.post(
            "/api/tasks/quotes",
            json={"request_id": "REQ-1"},
            headers=self.headers(),
        )
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(invalid.status_code, 422)


    def test_accounts_endpoints_require_individual_staff_session(self):
        response = self.client.get("/api/accounts/invoices")
        self.assertEqual(response.status_code, 401)

    def test_accounts_clerk_cannot_approve_or_register_po(self):
        clerk = accounts.add_user("test-clerk", "another-long-test-password", "accounts_clerk")
        cookie = accounts.create_session(clerk)
        response = self.client.post(
            "/api/accounts/po-header",
            headers={"Cookie": "nova_accounts_session=" + cookie},
            json={"po_reference":"PO-X","supplier_name":"Supplier",
                  "currency":"AED","approved_reference":"PO-APP"},
        )
        self.assertEqual(response.status_code, 403)

    def test_legacy_standalone_po_routes_are_disabled(self):
        header = self.client.post(
            "/api/accounts/po-header",
            headers={"Cookie": "nova_accounts_session=" + self.account_cookie},
            json={"po_reference":"PO-X","supplier_name":"Supplier",
                  "currency":"AED","approved_reference":"PO-APP"},
        )
        line = self.client.post(
            "/api/accounts/po-lines",
            headers={"Cookie": "nova_accounts_session=" + self.account_cookie},
            json={"po_reference":"PO-X","item_code":"X","quantity":1,
                  "unit_price":1,"currency":"AED"},
        )
        self.assertEqual(header.status_code, 410)
        self.assertEqual(line.status_code, 410)

    def test_po_finance_import_requires_pr_and_po_date(self):
        response = self.client.post(
            "/api/accounts/purchase-orders/import",
            headers={"Cookie": "nova_accounts_session=" + self.account_cookie},
            json={"po_reference":"PO-X","supplier_id":"SUP-X","currency":"AED",
                  "approval_reference":"APP-X","lines":[{"item_code":"X","quantity":1,"unit_price":1}]},
        )
        self.assertEqual(response.status_code, 422)

    def test_invoice_upload_allows_pdf_larger_than_json_payload_limit(self):
        response = self.client.post(
            "/api/accounts/invoices",
            headers={"Cookie": "nova_accounts_session=" + self.account_cookie},
            data={
                "supplier_name": "Steel Supplier",
                "invoice_number": "INV-LARGE-1",
                "po_reference": "PO-100",
                "invoice_date": "2026-12-01",
                "due_date": "2027-01-01",
                "currency": "AED",
                "total_amount": "1000.00",
            },
            files={"file": ("invoice.pdf", b"%PDF-1.4" + b"x" * 40000, "application/pdf")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["invoice"]["status"], "pending_review")

    def test_request_size_limit_is_enforced(self):
        response = self.client.post(
            "/api/tasks/quotes",
            content=b"x" * (api_bridge.MAX_BODY_BYTES + 1),
            headers={**self.headers(), "Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)


    @patch.dict("os.environ", {"ASI_ONE_API_KEY": "test-asi-key"})
    @patch("agents.api_bridge.requests.post")
    def test_general_company_assistant_allows_employee_and_uses_cross_functional_prompt(self, mock_post):
        response_body = MagicMock()
        response_body.json.return_value = {
            "choices": [{"message": {"content": "Finance answer grounded in the supplied evidence."}}]
        }
        response_body.raise_for_status.return_value = None
        mock_post.return_value = response_body

        response = self.client.post(
            "/api/copilot/answer",
            json={"question": "How can finance improve cash-flow forecasting?",
                  "evidence": "No live finance records supplied.",
                  "language": "en", "role": "employee", "task_type": "company_assistant"},
            headers=self.headers(),
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["read_only"])
        self.assertEqual(response.json()["provider"], "ASI:One")
        self.assertEqual(response.json()["model"], "asi1")
        self.assertEqual(response.json()["status"], "completed")
        self.assertTrue(response.json()["request_id"])
        prompt = mock_post.call_args.kwargs["json"]["messages"][0]["content"]
        self.assertIn("cross-functional enterprise adviser", prompt)
        self.assertIn("finance", prompt.lower())


if __name__ == "__main__":
    unittest.main()
