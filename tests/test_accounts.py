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

    def test_invoice_amount_must_be_positive(self):
        fields = self.fields()
        fields["total_amount"] = 0
        with self.assertRaisesRegex(ValueError, "أكبر من صفر"):
            accounts.save_invoice(content=b"%PDF-1.4\\ntest",
                                  content_type="application/pdf",
                                  original_name="invoice.pdf", **fields)


if __name__ == "__main__":
    unittest.main()
