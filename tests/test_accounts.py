import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agents import accounts
from PIL import Image


class AccountsInvoiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data_dir = self.root / "accounts"
        self.db_path = self.data_dir / "accounts.sqlite3"
        self.data_patch = patch.multiple(accounts, DATA_DIR=self.data_dir, DB_PATH=self.db_path)
        self.data_patch.start()

    def tearDown(self):
        self.data_patch.stop()
        self.temp.cleanup()

    def fields(self):
        return dict(
            supplier_name="Steel Supplier LLC", invoice_number="INV-100",
            po_reference="PO-100", invoice_date="2026-12-01",
            due_date="2027-01-01", currency="AED", total_amount=1250.50,
        )

    def test_valid_pdf_is_stored_and_linked_to_po(self):
        record = accounts.save_invoice(
            content=b"%PDF-1.4\\nminimal test pdf", content_type="application/pdf",
            original_name="invoice.pdf", **self.fields()
        )
        self.assertEqual(record["status"], "pending_review")
        self.assertEqual(record["po_reference"], "PO-100")
        self.assertTrue(accounts.invoice_path(record["invoice_id"]).is_file())
        self.assertEqual(len(accounts.list_invoices("PO-100")), 1)

    def test_duplicate_supplier_invoice_number_is_rejected(self):
        args = dict(content=b"%PDF-1.4\\ntest", content_type="application/pdf",
                    original_name="invoice.pdf", **self.fields())
        accounts.save_invoice(**args)
        with self.assertRaisesRegex(ValueError, "مسجلة مسبقاً"):
            accounts.save_invoice(**args)

    def test_invalid_pdf_and_unsupported_file_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "PDF غير صالح"):
            accounts.save_invoice(content=b"not pdf", content_type="application/pdf",
                                  original_name="bad.pdf", **self.fields())
        with self.assertRaisesRegex(ValueError, "الصيغ المقبولة"):
            accounts.save_invoice(content=b"abc", content_type="text/plain",
                                  original_name="invoice.txt", **self.fields())


    def test_phone_image_is_converted_to_pdf(self):
        image_bytes = io.BytesIO()
        Image.new("RGB", (320, 480), "white").save(image_bytes, format="JPEG")
        record = accounts.save_invoice(
            content=image_bytes.getvalue(), content_type="image/jpeg",
            original_name="camera.jpg", **self.fields()
        )
        saved = accounts.invoice_path(record["invoice_id"]).read_bytes()
        self.assertTrue(saved.startswith(b"%PDF-"))
        self.assertEqual(record["status"], "pending_review")


    def test_three_way_match_approval_and_payment_register(self):
        invoice = accounts.save_invoice(
            content=b"%PDF-1.4\\ntest", content_type="application/pdf",
            original_name="invoice.pdf", supplier_name="Supplier",
            invoice_number="INV-3W", po_reference="PO-3W",
            invoice_date="2026-12-01", due_date="2027-01-01",
            currency="AED", total_amount=100, subtotal=100,
        )
        accounts.upsert_po_header(po_reference="PO-3W", supplier_name="Supplier",
            currency="AED", approved_reference="PO-APPROVED-1", actor="buyer")
        accounts.upsert_po_line(po_reference="PO-3W", item_code="ITEM-1",
            description="Steel bar", quantity=10, unit_price=10, currency="AED", actor="buyer")
        accounts.add_grn_line(po_reference="PO-3W", item_code="ITEM-1",
            received_quantity=10, grn_reference="GRN-3W", received_date="2026-12-02", actor="store")
        result = accounts.set_invoice_lines(invoice["invoice_id"], [
            {"item_code":"ITEM-1","description":"Steel bar","quantity":10,"unit_price":10}
        ], "clerk")
        self.assertTrue(result["matched"])
        approved = accounts.review_invoice(invoice["invoice_id"], "approve", "manager",
            "Checked against documents", "APR-2026-001")
        self.assertEqual(approved["status"], "approved")
        scheduled = accounts.schedule_payment(invoice["invoice_id"], 100, "2027-01-01", "manager")
        self.assertEqual(scheduled["status"], "scheduled")
        paid = accounts.record_payment(invoice["invoice_id"], "BANK-REF-001", "manager")
        self.assertEqual(paid["status"], "paid")
        self.assertGreaterEqual(len(accounts.invoice_history(invoice["invoice_id"])), 4)

    def test_three_way_match_flags_quantity_and_price_variances(self):
        invoice = accounts.save_invoice(
            content=b"%PDF-1.4\\ntest", content_type="application/pdf",
            original_name="invoice.pdf", supplier_name="Supplier",
            invoice_number="INV-VAR", po_reference="PO-VAR",
            invoice_date="2026-12-01", due_date="2027-01-01",
            currency="AED", total_amount=150, subtotal=150,
        )
        accounts.upsert_po_header(po_reference="PO-VAR", supplier_name="Supplier",
            currency="AED", approved_reference="PO-APPROVED-2", actor="buyer")
        accounts.upsert_po_line(po_reference="PO-VAR", item_code="ITEM-X",
            description="Pipe", quantity=10, unit_price=10, currency="AED", actor="buyer")
        accounts.add_grn_line(po_reference="PO-VAR", item_code="ITEM-X",
            received_quantity=10, grn_reference="GRN-VAR", received_date="2026-12-02", actor="store")
        result = accounts.set_invoice_lines(invoice["invoice_id"], [
            {"item_code":"ITEM-X","description":"Pipe","quantity":15,"unit_price":10}
        ], "clerk")
        self.assertFalse(result["matched"])
        self.assertIn("match_exception", result["status"])
        with self.assertRaisesRegex(ValueError, "نجاح المطابقة"):
            accounts.review_invoice(invoice["invoice_id"], "approve", "manager", "", "APR-X")

    def test_supplier_mismatch_blocks_three_way_match(self):
        invoice = accounts.save_invoice(
            content=b"%PDF-1.4\\ntest", content_type="application/pdf",
            original_name="invoice.pdf", supplier_name="Different Supplier",
            invoice_number="INV-SUP", po_reference="PO-SUP",
            invoice_date="2026-12-01", due_date="2027-01-01",
            currency="AED", total_amount=10, subtotal=10,
        )
        accounts.upsert_po_header(po_reference="PO-SUP", supplier_name="PO Supplier",
            currency="AED", approved_reference="PO-APPROVED", actor="buyer")
        accounts.upsert_po_line(po_reference="PO-SUP", item_code="X",
            description="Part", quantity=1, unit_price=10, currency="AED", actor="buyer")
        accounts.add_grn_line(po_reference="PO-SUP", item_code="X",
            received_quantity=1, grn_reference="GRN-SUP", received_date="2026-12-02", actor="store")
        result = accounts.set_invoice_lines(invoice["invoice_id"], [
            {"item_code":"X","description":"Part","quantity":1,"unit_price":10}
        ], "clerk")
        self.assertFalse(result["matched"])
        self.assertTrue(any("المورد" in issue for issue in result["issues"]))

    def test_payment_installments_can_be_scheduled_but_never_auto_executed(self):
        invoice = accounts.save_invoice(
            content=b"%PDF-1.4\\ntest", content_type="application/pdf",
            original_name="invoice.pdf", supplier_name="Supplier",
            invoice_number="INV-PART", po_reference="PO-PART",
            invoice_date="2026-12-01", due_date="2027-01-01",
            currency="AED", total_amount=100, subtotal=100,
        )
        accounts.upsert_po_header(po_reference="PO-PART", supplier_name="Supplier",
            currency="AED", approved_reference="PO-APPROVED", actor="buyer")
        accounts.upsert_po_line(po_reference="PO-PART", item_code="X",
            description="Part", quantity=10, unit_price=10, currency="AED", actor="buyer")
        accounts.add_grn_line(po_reference="PO-PART", item_code="X",
            received_quantity=10, grn_reference="GRN-PART", received_date="2026-12-02", actor="store")
        accounts.set_invoice_lines(invoice["invoice_id"], [
            {"item_code":"X","description":"Part","quantity":10,"unit_price":10}
        ], "clerk")
        accounts.review_invoice(invoice["invoice_id"], "approve", "manager", "", "APR-PART")
        one = accounts.schedule_payment(invoice["invoice_id"], 40, "2026-12-20", "manager")
        two = accounts.schedule_payment(invoice["invoice_id"], 60, "2027-01-01", "manager")
        self.assertEqual(one["status"], "scheduled")
        self.assertEqual(two["status"], "scheduled")
        self.assertEqual(accounts.get_invoice(invoice["invoice_id"])["status"], "scheduled")

    def test_ocr_reports_missing_tesseract_without_failing_invoice_storage(self):
        with patch("agents.accounts.shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "OCR غير مهيأ"):
                accounts.ocr_document(b"%PDF-1.4\\ntest", "application/pdf")

    def test_invoice_amount_must_be_positive(self):
        fields = self.fields()
        fields["total_amount"] = 0
        with self.assertRaisesRegex(ValueError, "أكبر من صفر"):
            accounts.save_invoice(content=b"%PDF-1.4\\ntest",
                                  content_type="application/pdf",
                                  original_name="invoice.pdf", **fields)


    def test_cumulative_invoice_quantities_cannot_exceed_po_or_received_quantity(self):
        common = dict(content=b"%PDF-1.4\\ntest", content_type="application/pdf", original_name="invoice.pdf",
                      supplier_name="Supplier", po_reference="PO-CUM", invoice_date="2026-12-01",
                      due_date="2027-01-01", currency="AED", tax_amount=0, tax_rate=0)
        first = accounts.save_invoice(invoice_number="INV-CUM-1", total_amount=60, subtotal=60, **common)
        second = accounts.save_invoice(invoice_number="INV-CUM-2", total_amount=50, subtotal=50, **common)
        accounts.upsert_po_header(po_reference="PO-CUM", supplier_name="Supplier", currency="AED",
                                  approved_reference="PO-APP-CUM", actor="buyer")
        accounts.upsert_po_line(po_reference="PO-CUM", item_code="X", description="Part", quantity=10,
                                unit_price=10, currency="AED", actor="buyer")
        accounts.add_grn_line(po_reference="PO-CUM", item_code="X", received_quantity=10,
                              grn_reference="GRN-CUM", received_date="2026-12-02", actor="store")
        one = accounts.set_invoice_lines(first["invoice_id"], [{"item_code":"X","quantity":6,"unit_price":10}], "clerk")
        self.assertTrue(one["matched"])
        two = accounts.set_invoice_lines(second["invoice_id"], [{"item_code":"X","quantity":5,"unit_price":10}], "clerk")
        self.assertFalse(two["matched"])
        self.assertTrue(any("التراكمية" in issue or "المفوترة" in issue for issue in two["issues"]))
        self.assertEqual(two["lines"][0]["cumulative_invoiced_qty"], 11)

    def test_grn_duplicate_and_over_receipt_are_rejected(self):
        accounts.upsert_po_header(po_reference="PO-GRN", supplier_name="Supplier", currency="AED",
                                  approved_reference="PO-APP-GRN", actor="buyer")
        accounts.upsert_po_line(po_reference="PO-GRN", item_code="X", description="Part", quantity=5,
                                unit_price=10, currency="AED", actor="buyer")
        accounts.add_grn_line(po_reference="PO-GRN", item_code="X", received_quantity=3,
                              grn_reference="GRN-1", received_date="2026-12-02", actor="store")
        with self.assertRaisesRegex(ValueError, "مسبقاً"):
            accounts.add_grn_line(po_reference="PO-GRN", item_code="X", received_quantity=1,
                                  grn_reference="GRN-1", received_date="2026-12-02", actor="store")
        with self.assertRaisesRegex(ValueError, "تتجاوز كمية أمر الشراء"):
            accounts.add_grn_line(po_reference="PO-GRN", item_code="X", received_quantity=3,
                                  grn_reference="GRN-2", received_date="2026-12-03", actor="store")

if __name__ == "__main__":
    unittest.main()
