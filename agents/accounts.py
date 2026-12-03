"""Local invoice intake and procurement-linked accounts register.

Files and SQLite records live in the Codespace workspace; back them up before
operational use. This is an intake/review register, not a payment processor.
"""
from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageOps
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

MAX_INVOICE_BYTES = 10 * 1024 * 1024
DATA_DIR = Path(os.getenv("NOVA_ACCOUNTS_DATA_DIR", "data/accounts"))
DB_PATH = Path(os.getenv("NOVA_ACCOUNTS_DB_PATH", str(DATA_DIR / "accounts.sqlite3")))
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            invoice_id TEXT PRIMARY KEY,
            supplier_name TEXT NOT NULL,
            invoice_number TEXT NOT NULL,
            po_reference TEXT NOT NULL,
            invoice_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            currency TEXT NOT NULL,
            total_amount REAL NOT NULL,
            file_name TEXT NOT NULL,
            original_name TEXT NOT NULL,
            status TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            uploaded_by TEXT NOT NULL DEFAULT 'accounts'
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_invoices_po ON invoices(po_reference)
    """)
    connection.commit()
    return connection


def image_to_pdf(image_bytes: bytes) -> bytes:
    """Convert one supported phone image into a single-page A4 PDF."""
    import io

    with Image.open(io.BytesIO(image_bytes)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        page_w, page_h = A4
        margin = 28
        scale = min((page_w - 2 * margin) / image.width,
                    (page_h - 2 * margin) / image.height)
        width, height = image.width * scale, image.height * scale
        output = io.BytesIO()
        pdf = canvas.Canvas(output, pagesize=A4)
        pdf.drawImage(ImageReader(image), (page_w - width) / 2,
                      (page_h - height) / 2, width=width, height=height,
                      preserveAspectRatio=True, mask="auto")
        pdf.save()
        return output.getvalue()


def save_invoice(
    *, content: bytes, content_type: str, original_name: str,
    supplier_name: str, invoice_number: str, po_reference: str,
    invoice_date: str, due_date: str, currency: str, total_amount: float,
) -> dict:
    if not content or len(content) > MAX_INVOICE_BYTES:
        raise ValueError("الملف فارغ أو يتجاوز الحد الأقصى 10 MB.")
    supplier_name = supplier_name.strip()
    invoice_number = invoice_number.strip()
    po_reference = po_reference.strip()
    currency = currency.strip().upper()
    if not all((supplier_name, invoice_number, po_reference, invoice_date, due_date, currency)):
        raise ValueError("يرجى استكمال بيانات المورد ورقم الفاتورة وأمر الشراء والتواريخ والعملة.")
    if total_amount <= 0:
        raise ValueError("إجمالي الفاتورة يجب أن يكون أكبر من صفر.")

    if content_type == "application/pdf" or original_name.lower().endswith(".pdf"):
        if not content.startswith(b"%PDF-"):
            raise ValueError("محتوى PDF غير صالح.")
        pdf_bytes = content
        extension = ".pdf"
    elif content_type in ALLOWED_IMAGE_TYPES:
        try:
            pdf_bytes = image_to_pdf(content)
        except Exception as exc:
            raise ValueError("تعذر قراءة الصورة. استخدم JPG أو PNG أو WEBP واضحة.") from exc
        extension = ".pdf"
    else:
        raise ValueError("الصيغ المقبولة: PDF أو JPG أو PNG أو WEBP.")

    invoice_id = "INV-" + uuid.uuid4().hex[:12].upper()
    stored_name = invoice_id + extension
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target = DATA_DIR / stored_name
    temporary = target.with_suffix(".tmp")
    temporary.write_bytes(pdf_bytes)
    temporary.replace(target)
    now = datetime.now(timezone.utc).isoformat()

    try:
        with _connect() as db:
            duplicate = db.execute(
                "SELECT invoice_id FROM invoices WHERE lower(supplier_name)=lower(?) AND lower(invoice_number)=lower(?)",
                (supplier_name, invoice_number),
            ).fetchone()
            if duplicate:
                target.unlink(missing_ok=True)
                raise ValueError("هذه الفاتورة مسجلة مسبقاً لهذا المورد.")
            db.execute("""
                INSERT INTO invoices
                (invoice_id,supplier_name,invoice_number,po_reference,invoice_date,
                 due_date,currency,total_amount,file_name,original_name,status,uploaded_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (invoice_id,supplier_name,invoice_number,po_reference,invoice_date,
                  due_date,currency,float(total_amount),stored_name,
                  Path(original_name).name[:180],"pending_review",now))
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return get_invoice(invoice_id)


def list_invoices(po_reference: str = "") -> list[dict]:
    with _connect() as db:
        if po_reference.strip():
            rows = db.execute(
                "SELECT * FROM invoices WHERE lower(po_reference)=lower(?) ORDER BY uploaded_at DESC",
                (po_reference.strip(),),
            ).fetchall()
        else:
            rows = db.execute("SELECT * FROM invoices ORDER BY uploaded_at DESC LIMIT 250").fetchall()
    return [dict(row) for row in rows]


def get_invoice(invoice_id: str) -> dict:
    with _connect() as db:
        row = db.execute("SELECT * FROM invoices WHERE invoice_id=?", (invoice_id,)).fetchone()
    if row is None:
        raise KeyError(invoice_id)
    return dict(row)


def invoice_path(invoice_id: str) -> Path:
    record = get_invoice(invoice_id)
    path = DATA_DIR / record["file_name"]
    if not path.is_file():
        raise FileNotFoundError(invoice_id)
    return path
