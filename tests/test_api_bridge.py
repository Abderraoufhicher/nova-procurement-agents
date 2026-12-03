import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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


    def test_rfq_team_endpoint_requires_valid_payload_before_dispatch(self):
        response = self.client.post(
            "/api/rfq-team/start",
            json={"rfq_id": "RFQ-1", "request_number": "PR-1", "items": []},
            headers=self.headers(),
        )
        self.assertEqual(response.status_code, 422)

    def test_legacy_supplier_research_and_rfq_specialist_routes_are_disabled(self):
        supplier = self.client.post(
            "/api/tasks/supplier",
            json={"request_id": "REQ-1"},
            headers=self.headers(),
        )
        rfq = self.client.post(
            "/api/tasks/rfq",
            json={"request_id": "REQ-1"},
            headers=self.headers(),
        )
        self.assertEqual(supplier.status_code, 404)
        self.assertEqual(rfq.status_code, 404)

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


if __name__ == "__main__":
    unittest.main()
