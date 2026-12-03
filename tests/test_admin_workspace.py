import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from agents import accounts, admin_workspace, finance_integration


class AdminWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data_dir = self.root / "accounts"
        self.db_path = self.data_dir / "accounts.sqlite3"
        self.audit_path = self.root / "audit.sqlite3"
        self.data_patch = patch.multiple(accounts, DATA_DIR=self.data_dir, DB_PATH=self.db_path)
        self.data_patch.start()
        self.env_patch = patch.dict(os.environ, {
            "NOVA_ACCOUNTS_DATA_DIR": str(self.data_dir),
            "NOVA_ACCOUNTS_DB_PATH": str(self.db_path),
            "NOVA_AUDIT_DB_PATH": str(self.audit_path),
            "NOVA_BACKUP_ENCRYPTION_KEY": "test-only-key-with-at-least-32-characters",
        })
        self.env_patch.start()
        with accounts._connect() as db:
            admin_workspace._init(db)
            finance_integration._init(db)

    def tearDown(self):
        self.env_patch.stop()
        self.data_patch.stop()
        self.temp.cleanup()

    def create_invoice(self):
        return accounts.save_invoice(
            content=b"%PDF-1.4\\nminimal test pdf", content_type="application/pdf",
            original_name="invoice.pdf", supplier_name="Steel Supplier LLC",
            invoice_number="INV-ADMIN-01", po_reference="PO-ADMIN-01",
            invoice_date="2026-12-01", due_date="2027-01-01",
            currency="AED", subtotal=1000, tax_amount=50, tax_rate=5,
            total_amount=1050,
        )

    def test_purchase_request_submission_and_manager_approval(self):
        req = admin_workspace.create_purchase_request({
            "title": "Steel bars", "department": "Production",
            "quantity": 10, "unit": "pcs", "needed_by": "2027-01-15",
            "description": "ASTM A36",
        }, "buyer")
        self.assertEqual(req["status"], "submitted")
        with self.assertRaisesRegex(ValueError, "اعتماد طلب الشراء"):
            admin_workspace.review_purchase_request(req["request_id"], "convert", "buyer-manager",
                                                     po_reference="PO-NOT-APPROVED")
        self.assertEqual(len(admin_workspace.purchase_request_history(req["request_id"])), 1)
        reviewed = admin_workspace.review_purchase_request(req["request_id"], "review", "buyer-manager")
        self.assertEqual(reviewed["status"], "under_review")
        approved = admin_workspace.review_purchase_request(req["request_id"], "approve", "buyer-manager")
        self.assertEqual(approved["status"], "approved")
        converted = admin_workspace.review_purchase_request(req["request_id"], "convert", "buyer-manager",
                                                             po_reference="PO-ADMIN-01")
        self.assertEqual(converted["status"], "converted_to_po")
        history = admin_workspace.purchase_request_history(req["request_id"])
        self.assertEqual([x["action"] for x in history], ["submitted", "review", "approve", "convert"])

    def test_end_to_end_request_po_invoice_three_way_match_and_payment(self):
        req = admin_workspace.create_purchase_request({
            "title": "Steel bars", "department": "Production",
            "quantity": 10, "unit": "pcs", "needed_by": "2027-01-15",
        }, "buyer")
        admin_workspace.review_purchase_request(req["request_id"], "approve", "purchase-manager")
        admin_workspace.review_purchase_request(req["request_id"], "convert", "purchase-manager",
                                                po_reference="PO-ADMIN-01")
        supplier = finance_integration.register_supplier(
            legal_name="Steel Supplier LLC", actor="accounts-manager",
            supplier_code="STEEL-01", currency="AED",
        )
        po = finance_integration.import_purchase_order(
            po_reference="PO-ADMIN-01", supplier_id=supplier["supplier_id"],
            currency="AED", approval_reference="PO-APPROVED-01", actor="purchase-manager",
            pr_reference=req["request_id"], po_date="2026-12-01", tax_rate=5,
            lines=[{"item_code":"BAR-01","description":"Steel bar","quantity":10,"unit_price":100}],
        )
        self.assertEqual(po["po_total"], 1050)
        invoice = self.create_invoice()
        finance_integration.link_invoice_to_po(invoice["invoice_id"], "accounts-clerk")
        accounts.add_grn_line(po_reference="PO-ADMIN-01", item_code="BAR-01",
            received_quantity=10, grn_reference="GRN-ADMIN-01",
            received_date="2026-12-02", actor="store")
        match = accounts.set_invoice_lines(invoice["invoice_id"], [
            {"item_code":"BAR-01","description":"Steel bar","quantity":10,"unit_price":100}
        ], "accounts-clerk")
        self.assertTrue(match["matched"])
        approved = accounts.review_invoice(invoice["invoice_id"], "approve", "accounts-manager",
                                            "Verified", "INV-APPROVED-01")
        self.assertEqual(approved["status"], "approved")
        payment = finance_integration.schedule_installment(invoice["invoice_id"], 1050,
                                                            "2027-01-01", "accounts-manager")
        result = finance_integration.record_installment(payment["payment_id"],
                                                         "BANK-REFERENCE-01", "accounts-manager")
        self.assertEqual(result["invoice_status"], "paid")
        self.assertEqual(accounts.get_invoice(invoice["invoice_id"])["status"], "paid")

    def test_excel_export_has_department_sheets_and_scopes_procurement_role(self):
        self.create_invoice()
        admin_workspace.create_purchase_request({
            "title": "Pipe", "department": "Production", "quantity": 2,
            "unit": "pcs", "needed_by": "2027-02-01",
        }, "buyer")
        finance_workbook = load_workbook(io.BytesIO(admin_workspace.build_excel("accounts_manager")))
        self.assertIn("Invoices", finance_workbook.sheetnames)
        self.assertIn("Payments", finance_workbook.sheetnames)
        self.assertIn("Purchase Requests", finance_workbook.sheetnames)
        procurement_workbook = load_workbook(io.BytesIO(admin_workspace.build_excel("purchase_officer")))
        self.assertIn("Purchase Requests", procurement_workbook.sheetnames)
        self.assertNotIn("Invoices", procurement_workbook.sheetnames)
        self.assertNotIn("Payments", procurement_workbook.sheetnames)

    def test_backup_is_authenticated_encrypted_and_contains_documents(self):
        invoice = self.create_invoice()
        encrypted = admin_workspace.create_encrypted_backup()
        self.assertTrue(encrypted.startswith(admin_workspace.MAGIC))
        with zipfile.ZipFile(io.BytesIO(admin_workspace.decrypt_backup(encrypted))) as archive:
            names = archive.namelist()
            self.assertIn("accounts.sqlite3", names)
            self.assertIn("backup_manifest.json", names)
            self.assertTrue(any(name.startswith("accounts_files/") for name in names))
        self.assertTrue(accounts.invoice_path(invoice["invoice_id"]).is_file())

    def test_user_role_changes_preserve_last_active_accounts_manager(self):
        accounts.add_user("mainmanager", "long-test-password-123", "accounts_manager")
        accounts.add_user("buyer1", "long-test-password-456", "purchase_officer")
        with self.assertRaisesRegex(ValueError, "مدير حسابات نشط"):
            admin_workspace.update_user("mainmanager", active=False, actor="other")
        changed = admin_workspace.update_user("buyer1", role="purchase_manager", actor="mainmanager")
        self.assertEqual(changed["role"], "purchase_manager")

    def test_audit_event_is_metadata_only_and_readable(self):
        self.assertTrue(admin_workspace.record_event("buyer", "purchase_officer", "POST",
                                                     "/api/admin/purchase-requests", 201, "PR-123"))
        events = admin_workspace.audit_events()
        self.assertEqual(events[0]["actor"], "buyer")
        self.assertEqual(events[0]["entity_id"], "PR-123")
        self.assertNotIn("payload", events[0])


if __name__ == "__main__":
    unittest.main()
