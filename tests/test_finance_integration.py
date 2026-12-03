import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agents import accounts, admin_workspace, finance_integration


class FinanceIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.data_patch = patch.multiple(
            accounts, DATA_DIR=root / "accounts", DB_PATH=root / "accounts" / "accounts.sqlite3"
        )
        self.data_patch.start()

    def tearDown(self):
        self.data_patch.stop()
        self.temp.cleanup()

    def create_approved_pr(self, po_reference):
        request = admin_workspace.create_purchase_request({
            "title": "Test PO request", "description": "Approved request for integration test",
            "department": "Production", "quantity": 10, "unit": "pcs",
            "needed_by": "2027-01-15"
        }, "requester")
        admin_workspace.review_purchase_request(request["request_id"], "approve", "purchase_manager")
        admin_workspace.review_purchase_request(request["request_id"], "convert", "purchase_manager",
                                                 po_reference=po_reference)
        return request["request_id"]

    def create_supplier_and_po(self):
        supplier = finance_integration.register_supplier(
            legal_name="Steel Supplier LLC", actor="manager",
            supplier_code="STEEL-01", currency="AED", email="ap@example.test"
        )
        pr_reference = self.create_approved_pr("PO-2026-100")
        po = finance_integration.import_purchase_order(
            po_reference="PO-2026-100", supplier_id=supplier["supplier_id"],
            currency="AED", approval_reference="APPROVED-PO-100", actor="manager",
            pr_reference=pr_reference, po_date="2026-12-01", tax_rate=5,
            lines=[{"item_code":"BAR-01","description":"Steel bar","quantity":10,"unit_price":100}]
        )
        return supplier, po

    def create_invoice(self, supplier_name="Steel Supplier LLC"):
        return accounts.save_invoice(
            content=b"%PDF-1.4\\nminimal test pdf", content_type="application/pdf",
            original_name="invoice.pdf", supplier_name=supplier_name,
            invoice_number="INV-2026-100", po_reference="PO-2026-100",
            invoice_date="2026-12-01", due_date="2027-01-01",
            currency="AED", subtotal=1000, tax_amount=50, tax_rate=5,
            total_amount=1050
        )

    def test_supplier_po_invoice_link_and_po_total(self):
        supplier, po = self.create_supplier_and_po()
        self.assertEqual(po["supplier_id"], supplier["supplier_id"])
        self.assertEqual(po["po_total"], 1050)
        invoice = self.create_invoice()
        linked = finance_integration.link_invoice_to_po(invoice["invoice_id"], "clerk")
        self.assertTrue(linked["linked"])
        self.assertEqual(linked["supplier_id"], supplier["supplier_id"])

    def test_invoice_vat_rate_must_match_approved_po(self):
        self.create_supplier_and_po()
        invoice = self.create_invoice()
        with accounts._connect() as db:
            db.execute("UPDATE invoices SET tax_rate=0,tax_amount=0,subtotal=1000,total_amount=1000 WHERE invoice_id=?",
                       (invoice["invoice_id"],))
        with self.assertRaisesRegex(ValueError, "نسبة ضريبة الفاتورة"):
            finance_integration.link_invoice_to_po(invoice["invoice_id"], "clerk")

    def test_invoice_supplier_mismatch_cannot_be_linked(self):
        self.create_supplier_and_po()
        invoice = self.create_invoice("Other Supplier LLC")
        with self.assertRaisesRegex(ValueError, "المورد"):
            finance_integration.link_invoice_to_po(invoice["invoice_id"], "clerk")

    def test_currency_mismatch_cannot_be_linked(self):
        self.create_supplier_and_po()
        invoice = self.create_invoice()
        with accounts._connect() as db:
            db.execute("UPDATE invoices SET currency='USD' WHERE invoice_id=?",
                       (invoice["invoice_id"],))
        with self.assertRaisesRegex(ValueError, "عملة"):
            finance_integration.link_invoice_to_po(invoice["invoice_id"], "clerk")

    def test_installments_record_partial_then_full_payment(self):
        supplier, po = self.create_supplier_and_po()
        invoice = self.create_invoice()
        finance_integration.link_invoice_to_po(invoice["invoice_id"], "clerk")
        accounts.add_grn_line(po_reference="PO-2026-100", item_code="BAR-01",
            received_quantity=10, grn_reference="GRN-2026-100",
            received_date="2026-12-02", actor="store")
        accounts.set_invoice_lines(invoice["invoice_id"], [
            {"item_code":"BAR-01","description":"Steel bar","quantity":10,"unit_price":100}
        ], "clerk")
        accounts.review_invoice(invoice["invoice_id"], "approve", "manager", "checked", "APR-100")
        first = finance_integration.schedule_installment(invoice["invoice_id"], 400, "2026-12-20", "manager")
        second = finance_integration.schedule_installment(invoice["invoice_id"], 650, "2027-01-01", "manager")
        with self.assertRaisesRegex(ValueError, "الرصيد"):
            finance_integration.schedule_installment(invoice["invoice_id"], 1, "2027-01-02", "manager")
        recorded = finance_integration.record_installment(first["payment_id"], "BANK-REF-400", "manager")
        self.assertEqual(recorded["invoice_status"], "partially_paid")
        self.assertEqual(accounts.get_invoice(invoice["invoice_id"])["status"], "partially_paid")
        recorded = finance_integration.record_installment(second["payment_id"], "BANK-REF-650", "manager")
        self.assertEqual(recorded["invoice_status"], "paid")
        overview = finance_integration.payment_overview(invoice["invoice_id"])
        self.assertEqual(overview[0]["paid_total"], 1050)
        self.assertTrue(all(x["status"] == "recorded" for x in overview))

    def test_po_supplier_cannot_be_changed(self):
        supplier, po = self.create_supplier_and_po()
        other = finance_integration.register_supplier(
            legal_name="Other Supplier LLC", actor="manager", currency="AED"
        )
        with self.assertRaisesRegex(ValueError, "تغيير المورد"):
            finance_integration.import_purchase_order(
                po_reference="PO-2026-100", supplier_id=other["supplier_id"],
                currency="AED", approval_reference="APPROVAL-2", actor="manager",
                pr_reference=po["pr_reference"], po_date="2026-12-01",
                lines=[{"item_code":"BAR-01","quantity":10,"unit_price":100}]
            )


    def test_po_revision_is_audited_and_locked_after_receipt(self):
        supplier, po = self.create_supplier_and_po()
        revised = finance_integration.revise_purchase_order("PO-2026-100", [
            {"item_code":"BAR-01","description":"Steel bar revised","quantity":12,"unit_price":105,"unit":"pcs","specification":"ASTM A36","tax_rate":5}
        ], "PO-REV-01", "manager", "Supplier quotation corrected")
        self.assertEqual(revised["revision_no"], 2)
        self.assertEqual(revised["lines"][0]["quantity"], 12)
        history = finance_integration.purchase_order_history("PO-2026-100")
        self.assertEqual(history["revisions"][0]["revision_reference"], "PO-REV-01")
        accounts.add_grn_line(po_reference="PO-2026-100", item_code="BAR-01",
            received_quantity=2, grn_reference="GRN-REV-01", received_date="2026-12-02", actor="store")
        with self.assertRaisesRegex(ValueError, "بعد تسجيل أي استلام"):
            finance_integration.revise_purchase_order("PO-2026-100", [
                {"item_code":"BAR-01","quantity":12,"unit_price":105}
            ], "PO-REV-02", "manager", "Attempted change after receipt")

    def test_approved_po_cannot_be_mutated_through_legacy_upsert(self):
        self.create_supplier_and_po()
        with self.assertRaisesRegex(ValueError, "المعتمد غير قابلة للتعديل"):
            accounts.upsert_po_line(po_reference="PO-2026-100", item_code="BAR-01",
                description="Changed", quantity=99, unit_price=1, currency="AED", actor="manager")

    def test_po_line_discount_vat_shipping_and_total_are_calculated(self):
        supplier = finance_integration.register_supplier(legal_name="Tax Supplier LLC", actor="manager", currency="AED")
        pr_reference = self.create_approved_pr("PO-COST-01")
        po = finance_integration.import_purchase_order(
            po_reference="PO-COST-01", supplier_id=supplier["supplier_id"], currency="AED",
            approval_reference="APP-COST-01", actor="manager", pr_reference=pr_reference,
            po_date="2026-12-01", discount_amount=10, shipping_cost=20, tax_rate=5,
            lines=[{"item_code":"X","description":"Part","quantity":10,"unit_price":100,"discount_rate":10}],
        )
        self.assertEqual(po["po_subtotal"], 890)
        self.assertEqual(po["po_tax_total"], 45.5)
        self.assertEqual(po["po_total"], 955.5)
        self.assertEqual(po["lines"][0]["overall_discount"], 10)
        self.assertEqual(po["lines"][0]["unit"], "")

    def test_po_import_rejects_empty_pr_reference(self):
        supplier = finance_integration.register_supplier(legal_name="No PR Supplier LLC", actor="manager", currency="AED")
        with self.assertRaisesRegex(ValueError, "مرجع طلب الشراء PR"):
            finance_integration.import_purchase_order(
                po_reference="PO-NO-PR", supplier_id=supplier["supplier_id"], currency="AED",
                approval_reference="APP-NO-PR", actor="manager", po_date="2026-12-01",
                lines=[{"item_code":"X","quantity":1,"unit_price":1}],
            )

    def test_po_import_requires_an_approved_pr_when_reference_is_supplied(self):
        supplier = finance_integration.register_supplier(legal_name="PR Supplier LLC", actor="manager", currency="AED")
        with self.assertRaisesRegex(ValueError, "تحويل طلب الشراء المعتمد"):
            finance_integration.import_purchase_order(
                po_reference="PO-BAD-PR", supplier_id=supplier["supplier_id"], currency="AED",
                approval_reference="APP-BAD", actor="manager", pr_reference="PR-NOT-FOUND",
                po_date="2026-12-01", lines=[{"item_code":"X","quantity":1,"unit_price":1}],
            )

    def test_invoice_matches_discounted_po_net_unit_price(self):
        supplier = finance_integration.register_supplier(legal_name="Discount Supplier LLC", actor="manager", currency="AED")
        pr_reference = self.create_approved_pr("PO-DISC-01")
        finance_integration.import_purchase_order(
            po_reference="PO-DISC-01", supplier_id=supplier["supplier_id"], currency="AED",
            approval_reference="APP-DISC-01", actor="manager", pr_reference=pr_reference, po_date="2026-12-01", tax_rate=5,
            lines=[{"item_code":"X","quantity":10,"unit_price":100,"discount_rate":10,"tax_rate":5}],
        )
        invoice = accounts.save_invoice(content=b"%PDF-1.4\\ntest",content_type="application/pdf",
            original_name="discount.pdf",supplier_name="Discount Supplier LLC",invoice_number="INV-DISC-01",
            po_reference="PO-DISC-01",invoice_date="2026-12-01",due_date="2027-01-01",
            currency="AED",subtotal=900,tax_amount=45,tax_rate=5,total_amount=945)
        finance_integration.link_invoice_to_po(invoice["invoice_id"],"clerk")
        accounts.add_grn_line(po_reference="PO-DISC-01",item_code="X",received_quantity=10,
            grn_reference="GRN-DISC-01",received_date="2026-12-02",actor="store")
        result=accounts.set_invoice_lines(invoice["invoice_id"],[{"item_code":"X","quantity":10,"unit_price":90}],"clerk")
        self.assertTrue(result["matched"])
        self.assertEqual(result["lines"][0]["po_effective_unit_price"],90)

if __name__ == "__main__":
    unittest.main()
