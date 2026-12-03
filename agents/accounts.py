"""Accounts, invoice review, three-way matching and payment scheduling.

No payment is executed. PO and GRN records are entered/imported as evidence
until a trusted procurement/inventory integration is configured.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import math
import os
import secrets
import shutil
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageOps
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

MAX_INVOICE_BYTES = 10 * 1024 * 1024
DATA_DIR = Path(os.getenv("NOVA_ACCOUNTS_DATA_DIR", "data/accounts"))
DB_PATH = Path(os.getenv("NOVA_ACCOUNTS_DB_PATH", str(DATA_DIR / "accounts.sqlite3")))
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
VALID_ROLES = {"purchase_officer", "purchase_manager", "accounts_clerk", "accounts_manager", "procurement_viewer"}
SESSION_SECRET = os.getenv("NOVA_ACCOUNTS_SESSION_SECRET", "")
SESSION_TTL = 8 * 60 * 60


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS invoices (
        invoice_id TEXT PRIMARY KEY, supplier_name TEXT NOT NULL, invoice_number TEXT NOT NULL,
        po_reference TEXT NOT NULL, invoice_date TEXT NOT NULL, due_date TEXT NOT NULL,
        currency TEXT NOT NULL, total_amount REAL NOT NULL, file_name TEXT NOT NULL,
        original_name TEXT NOT NULL, status TEXT NOT NULL, uploaded_at TEXT NOT NULL,
        uploaded_by TEXT NOT NULL DEFAULT 'accounts')""")
    _add_columns(db, "invoices", {
        "subtotal": "REAL NOT NULL DEFAULT 0", "tax_amount": "REAL NOT NULL DEFAULT 0",
        "tax_rate": "REAL NOT NULL DEFAULT 0", "review_note": "TEXT NOT NULL DEFAULT ''",
        "approved_by": "TEXT NOT NULL DEFAULT ''", "approved_at": "TEXT NOT NULL DEFAULT ''",
        "approval_reference": "TEXT NOT NULL DEFAULT ''",
    })
    db.executescript("""
    CREATE INDEX IF NOT EXISTS idx_invoices_po ON invoices(po_reference);
    CREATE TABLE IF NOT EXISTS accounts_users(
      username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, salt TEXT NOT NULL,
      role TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS po_headers(
      po_reference TEXT PRIMARY KEY, supplier_name TEXT NOT NULL, currency TEXT NOT NULL,
      approved_reference TEXT NOT NULL DEFAULT '', updated_by TEXT NOT NULL, updated_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS po_lines(
      line_id TEXT PRIMARY KEY, po_reference TEXT NOT NULL, item_code TEXT NOT NULL,
      description TEXT NOT NULL, quantity REAL NOT NULL, unit_price REAL NOT NULL,
      currency TEXT NOT NULL, UNIQUE(po_reference,item_code));
    CREATE TABLE IF NOT EXISTS grn_lines(
      grn_line_id TEXT PRIMARY KEY, po_reference TEXT NOT NULL, item_code TEXT NOT NULL,
      received_quantity REAL NOT NULL, grn_reference TEXT NOT NULL, received_date TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS idx_po_lines ON po_lines(po_reference,item_code);
    CREATE INDEX IF NOT EXISTS idx_grn_lines ON grn_lines(po_reference,item_code);
    CREATE TABLE IF NOT EXISTS invoice_lines(
      line_id TEXT PRIMARY KEY, invoice_id TEXT NOT NULL, item_code TEXT NOT NULL,
      description TEXT NOT NULL, quantity REAL NOT NULL, unit_price REAL NOT NULL,
      line_total REAL NOT NULL, FOREIGN KEY(invoice_id) REFERENCES invoices(invoice_id));
    CREATE TABLE IF NOT EXISTS invoice_events(
      event_id TEXT PRIMARY KEY, invoice_id TEXT NOT NULL, event TEXT NOT NULL,
      actor TEXT NOT NULL, note TEXT NOT NULL, reference TEXT NOT NULL,
      created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS payment_schedule(
      payment_id TEXT PRIMARY KEY, invoice_id TEXT NOT NULL, due_date TEXT NOT NULL,
      amount REAL NOT NULL, currency TEXT NOT NULL, status TEXT NOT NULL,
      payment_reference TEXT NOT NULL DEFAULT '', recorded_by TEXT NOT NULL,
      recorded_at TEXT NOT NULL);
    """)
    db.commit()
    return db


def _add_columns(db, table, columns):
    existing = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
    for name, definition in columns.items():
        if name not in existing:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def _now():
    return datetime.now(timezone.utc).isoformat()


def _event(db, invoice_id, event, actor, note="", reference=""):
    db.execute("INSERT INTO invoice_events VALUES (?,?,?,?,?,?,?)",
               ("EVT-" + uuid.uuid4().hex[:12], invoice_id, event, actor,
                note[:1000], reference[:160], _now()))


def _open_image(image_bytes: bytes):
    try:
        from pillow_heif import register_heif_opener
        register_heif_opener()
    except ImportError:
        pass
    return Image.open(io.BytesIO(image_bytes))


def image_to_pdf(image_bytes: bytes) -> bytes:
    with _open_image(image_bytes) as source:
        if source.width * source.height > 30_000_000:
            raise ValueError("الصورة تتجاوز الحد الآمن للأبعاد.")
        image = ImageOps.exif_transpose(source).convert("RGB")
        page_w, page_h = A4
        margin = 28
        scale = min((page_w - 2 * margin) / image.width, (page_h - 2 * margin) / image.height)
        width, height = image.width * scale, image.height * scale
        output = io.BytesIO()
        pdf = canvas.Canvas(output, pagesize=A4)
        pdf.drawImage(ImageReader(image), (page_w-width)/2, (page_h-height)/2,
                      width=width, height=height, preserveAspectRatio=True, mask="auto")
        pdf.save()
        return output.getvalue()


def save_invoice(*, content, content_type, original_name, supplier_name, invoice_number,
                 po_reference, invoice_date, due_date, currency, total_amount,
                 subtotal=0, tax_amount=0, tax_rate=0, uploaded_by="accounts"):
    if not content or len(content) > MAX_INVOICE_BYTES:
        raise ValueError("الملف فارغ أو يتجاوز 10 MB.")
    supplier_name, invoice_number, po_reference = supplier_name.strip(), invoice_number.strip(), po_reference.strip()
    currency = currency.strip().upper()
    if not all((supplier_name, invoice_number, po_reference, invoice_date, due_date, currency)):
        raise ValueError("بيانات المورد والفاتورة وأمر الشراء والتواريخ والعملة مطلوبة.")
    if total_amount <= 0:
        raise ValueError("الإجمالي النهائي يجب أن يكون أكبر من صفر.")
    if subtotal < 0 or tax_amount < 0 or tax_rate < 0:
        raise ValueError("تحقق من الإجمالي والضريبة.")
    try:
        datetime.strptime(invoice_date, "%Y-%m-%d")
        datetime.strptime(due_date, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("صيغة التاريخ يجب أن تكون YYYY-MM-DD.") from exc
    if due_date < invoice_date:
        raise ValueError("تاريخ الاستحقاق لا يمكن أن يسبق تاريخ الفاتورة.")
    if content_type == "application/pdf" or original_name.lower().endswith(".pdf"):
        if not content.startswith(b"%PDF-"):
            raise ValueError("محتوى PDF غير صالح.")
        pdf_bytes = content
    elif content_type in ALLOWED_IMAGE_TYPES:
        try:
            pdf_bytes = image_to_pdf(content)
        except Exception as exc:
            raise ValueError("تعذرت قراءة الصورة. استخدم JPG أو PNG أو WEBP.") from exc
    else:
        raise ValueError("الصيغ المقبولة: PDF أو JPG أو PNG أو WEBP أو HEIC.")
    invoice_id = "INV-" + uuid.uuid4().hex[:12].upper()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target = DATA_DIR / (invoice_id + ".pdf")
    temp = target.with_suffix(".tmp")
    temp.write_bytes(pdf_bytes)
    temp.replace(target)
    try:
        with _connect() as db:
            duplicate = db.execute("SELECT invoice_id FROM invoices WHERE lower(supplier_name)=lower(?) AND lower(invoice_number)=lower(?)",
                                   (supplier_name, invoice_number)).fetchone()
            if duplicate:
                raise ValueError("هذه الفاتورة مسجلة مسبقاً لهذا المورد.")
            db.execute("""INSERT INTO invoices
              (invoice_id,supplier_name,invoice_number,po_reference,invoice_date,due_date,currency,
               total_amount,file_name,original_name,status,uploaded_at,uploaded_by,subtotal,tax_amount,tax_rate)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (invoice_id,supplier_name,invoice_number,po_reference,invoice_date,due_date,currency,
               float(total_amount),target.name,Path(original_name).name[:180],"pending_review",
               _now(),uploaded_by,float(subtotal),float(tax_amount),float(tax_rate)))
            _event(db, invoice_id, "uploaded", uploaded_by, "Invoice received")
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return get_invoice(invoice_id)


def get_invoice(invoice_id):
    with _connect() as db:
        row = db.execute("SELECT * FROM invoices WHERE invoice_id=?", (invoice_id,)).fetchone()
    if row is None:
        raise KeyError(invoice_id)
    return dict(row)


def list_invoices(po_reference=""):
    with _connect() as db:
        if po_reference.strip():
            rows = db.execute("SELECT * FROM invoices WHERE lower(po_reference)=lower(?) ORDER BY uploaded_at DESC",
                              (po_reference.strip(),)).fetchall()
        else:
            rows = db.execute("SELECT * FROM invoices ORDER BY uploaded_at DESC LIMIT 250").fetchall()
    return [dict(r) for r in rows]


def invoice_path(invoice_id):
    path = DATA_DIR / get_invoice(invoice_id)["file_name"]
    if not path.is_file():
        raise FileNotFoundError(invoice_id)
    return path



def ocr_document(content: bytes, content_type: str, languages: str = "eng+ara") -> dict:
    """Extract review text from up to five invoice pages; requires Tesseract in runtime."""
    if not shutil.which("tesseract"):
        raise RuntimeError("OCR غير مهيأ. ثبّت tesseract-ocr وبيانات eng/ara داخل Codespace.")
    try:
        import pytesseract
        from PIL import Image
        if content_type == "application/pdf" or content.startswith(b"%PDF-"):
            import fitz
            doc = fitz.open(stream=content, filetype="pdf")
            chunks = []
            for page in doc[:5]:
                pix = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
                image = Image.open(io.BytesIO(pix.tobytes("png")))
                chunks.append(pytesseract.image_to_string(image, lang=languages))
            doc.close()
            text = "\n".join(chunks)
        elif content_type in ALLOWED_IMAGE_TYPES:
            image = _open_image(content)
            if image.width * image.height > 30_000_000:
                raise ValueError("الصورة تتجاوز الحد الآمن للأبعاد.")
            text = pytesseract.image_to_string(ImageOps.exif_transpose(image), lang=languages)
        else:
            raise ValueError("صيغة OCR المدعومة PDF أو JPG أو PNG أو WEBP أو HEIC.")
        return {"text": text[:20000], "pages_limit": 5,
                "notice": "النص المستخرج مسودة آلية وقد يحتوي أخطاء؛ راجع الأصل قبل اعتماد أي رقم."}
    except ValueError:
        raise
    except Exception as exc:
        raise RuntimeError("تعذر استخراج النص. تحقق من تثبيت لغات OCR وصحة الملف.") from exc


def create_user(username, password, role):
    username = username.strip().lower()
    if len(username) < 3 or len(password) < 12 or role not in VALID_ROLES:
        raise ValueError("اسم المستخدم 3 أحرف على الأقل، وكلمة المرور 12 حرفاً على الأقل، والدور صالح.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    with _connect() as db:
        if db.execute("SELECT 1 FROM accounts_users LIMIT 1").fetchone():
            raise ValueError("Bootstrap is closed: at least one account user already exists.")
        db.execute("INSERT INTO accounts_users VALUES (?,?,?,?,1,?)",
                   (username, digest.hex(), salt.hex(), role, _now()))
    return {"username": username, "role": role}


def add_user(username, password, role):
    username = username.strip().lower()
    if len(username) < 3 or len(password) < 12 or role not in VALID_ROLES:
        raise ValueError("بيانات المستخدم أو الدور غير صالح.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    with _connect() as db:
        db.execute("INSERT INTO accounts_users VALUES (?,?,?,?,1,?)",
                   (username, digest.hex(), salt.hex(), role, _now()))
    return {"username": username, "role": role}


def verify_user(username, password):
    with _connect() as db:
        row = db.execute("SELECT * FROM accounts_users WHERE username=? AND active=1",
                         (username.strip().lower(),)).fetchone()
    if not row:
        hashlib.pbkdf2_hmac("sha256", password.encode(), b"\0"*16, 310000)
        return None
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(row["salt"]), 310000)
    if not hmac.compare_digest(actual.hex(), row["password_hash"]):
        return None
    return {"username": row["username"], "role": row["role"]}


def create_session(user):
    if len(SESSION_SECRET) < 32:
        raise RuntimeError("NOVA_ACCOUNTS_SESSION_SECRET must contain at least 32 characters.")
    import base64
    payload = json.dumps({"u": user["username"], "r": user["role"],
                          "e": int((datetime.now(timezone.utc)+timedelta(seconds=SESSION_TTL)).timestamp())},
                         separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    sig = hmac.new(SESSION_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()
    return body + "." + sig


def read_session(token):
    if not token or len(SESSION_SECRET) < 32:
        return None
    import base64
    try:
        body, signature = token.rsplit(".", 1)
        expected = hmac.new(SESSION_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if int(payload["e"]) < int(datetime.now(timezone.utc).timestamp()):
            return None
        with _connect() as db:
            row = db.execute("SELECT role,active FROM accounts_users WHERE username=?",
                             (payload["u"],)).fetchone()
        if not row or not row["active"] or row["role"] != payload["r"]:
            return None
        return {"username": payload["u"], "role": payload["r"]}
    except Exception:
        return None


def user_count():
    with _connect() as db:
        return db.execute("SELECT COUNT(*) FROM accounts_users WHERE active=1").fetchone()[0]


def upsert_po_header(*, po_reference, supplier_name, currency, approved_reference, actor):
    if not po_reference.strip() or not supplier_name.strip() or not currency.strip() or not approved_reference.strip():
        raise ValueError("رقم PO والمورد والعملة ومرجع اعتماد أمر الشراء مطلوبة.")
    with _connect() as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='finance_po_meta'").fetchone()
        if exists:
            locked = db.execute("SELECT status FROM finance_po_meta WHERE lower(po_reference)=lower(?)", (po_reference.strip(),)).fetchone()
            if locked and locked["status"] in ("approved", "issued", "partially_received", "completed"):
                raise ValueError("أمر الشراء المعتمد محمي؛ استخدم إجراء تعديل رسمي بإصدار جديد.")
        db.execute("""INSERT INTO po_headers
          (po_reference,supplier_name,currency,approved_reference,updated_by,updated_at)
          VALUES (?,?,?,?,?,?)
          ON CONFLICT(po_reference) DO UPDATE SET supplier_name=excluded.supplier_name,
          currency=excluded.currency,approved_reference=excluded.approved_reference,
          updated_by=excluded.updated_by,updated_at=excluded.updated_at""",
          (po_reference.strip(),supplier_name.strip(),currency.strip().upper(),
           approved_reference.strip(),actor,_now()))
    return {"po_reference":po_reference,"supplier_name":supplier_name,"status":"registered"}

def upsert_po_line(*, po_reference, item_code, description, quantity, unit_price, currency, actor):
    if not po_reference.strip() or not item_code.strip() or not math.isfinite(float(quantity)) or not math.isfinite(float(unit_price)) or quantity <= 0 or unit_price < 0:
        raise ValueError("بيانات بند أمر الشراء غير صالحة.")
    with _connect() as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='finance_po_meta'").fetchone()
        if exists:
            locked = db.execute("SELECT status FROM finance_po_meta WHERE lower(po_reference)=lower(?)", (po_reference.strip(),)).fetchone()
            if locked and locked["status"] in ("approved", "issued", "partially_received", "completed"):
                raise ValueError("بنود أمر الشراء المعتمد غير قابلة للتعديل المباشر؛ أنشئ Revision.")
        header = db.execute("SELECT currency FROM po_headers WHERE lower(po_reference)=lower(?)", (po_reference.strip(),)).fetchone()
        if not header: raise ValueError("يجب تسجيل رأس أمر الشراء قبل إضافة البنود.")
        if header["currency"] != currency.strip().upper(): raise ValueError("عملة البند يجب أن تطابق عملة رأس أمر الشراء.")
        db.execute("""INSERT INTO po_lines (line_id,po_reference,item_code,description,quantity,unit_price,currency) VALUES (?,?,?,?,?,?,?)
          ON CONFLICT(po_reference,item_code) DO UPDATE SET description=excluded.description,
          quantity=excluded.quantity,unit_price=excluded.unit_price,currency=excluded.currency""",
          ("POL-"+uuid.uuid4().hex[:10],po_reference.strip(),item_code.strip(),description.strip(),
           float(quantity),float(unit_price),currency.strip().upper()))
    return {"po_reference": po_reference, "item_code": item_code, "saved_by": actor}

def add_grn_line(*, po_reference, item_code, received_quantity, grn_reference, received_date, actor):
    try: received_quantity = float(received_quantity)
    except (TypeError, ValueError) as exc: raise ValueError("كمية الاستلام غير صالحة.") from exc
    if not po_reference.strip() or not item_code.strip() or not math.isfinite(received_quantity) or received_quantity <= 0 or not grn_reference.strip():
        raise ValueError("بيانات الاستلام غير صالحة.")
    try: datetime.strptime(received_date, "%Y-%m-%d")
    except (TypeError, ValueError) as exc: raise ValueError("تاريخ الاستلام يجب أن يكون YYYY-MM-DD.") from exc
    with _connect() as db:
        meta_table = db.execute("SELECT 1 FROM sqlite_master WHERE type=? AND name=?", ("table","finance_po_meta")).fetchone()
        meta = db.execute("SELECT status FROM finance_po_meta WHERE lower(po_reference)=lower(?)", (po_reference.strip(),)).fetchone() if meta_table else None
        if not meta or meta["status"] not in ("approved","issued","partially_received"):
            raise ValueError("لا يمكن تسجيل GRN إلا لأمر شراء معتمد ومسجل في سجل الحسابات.")
        po = db.execute("SELECT quantity FROM po_lines WHERE lower(po_reference)=lower(?) AND lower(item_code)=lower(?)", (po_reference.strip(),item_code.strip())).fetchone()
        if not po: raise ValueError("لا يمكن تسجيل استلام لصنف غير موجود في أمر الشراء.")
        duplicate = db.execute("SELECT 1 FROM grn_lines WHERE lower(po_reference)=lower(?) AND lower(item_code)=lower(?) AND lower(grn_reference)=lower(?)", (po_reference.strip(),item_code.strip(),grn_reference.strip())).fetchone()
        if duplicate: raise ValueError("بند الاستلام مسجل مسبقاً لنفس رقم GRN والصنف.")
        received = db.execute("SELECT COALESCE(SUM(received_quantity),0) q FROM grn_lines WHERE lower(po_reference)=lower(?) AND lower(item_code)=lower(?)", (po_reference.strip(),item_code.strip())).fetchone()["q"]
        if float(received)+float(received_quantity) > float(po["quantity"])+1e-6: raise ValueError("كمية الاستلام التراكمية تتجاوز كمية أمر الشراء.")
        db.execute("INSERT INTO grn_lines VALUES (?,?,?,?,?,?)", ("GRN-"+uuid.uuid4().hex[:10],po_reference.strip(),item_code.strip(),float(received_quantity),grn_reference.strip(),received_date))
        meta_table = db.execute("SELECT 1 FROM sqlite_master WHERE type=? AND name=?", ("table","finance_po_meta")).fetchone()
        if meta_table:
            remaining = db.execute("""SELECT COUNT(*) FROM po_lines p
                WHERE lower(p.po_reference)=lower(?) AND COALESCE((SELECT SUM(g.received_quantity)
                    FROM grn_lines g WHERE lower(g.po_reference)=lower(p.po_reference)
                    AND lower(g.item_code)=lower(p.item_code)),0) < p.quantity-0.000001""",
                (po_reference.strip(),)).fetchone()[0]
            new_status = "completed" if remaining == 0 else "partially_received"
            db.execute("UPDATE finance_po_meta SET status=? WHERE lower(po_reference)=lower(?) AND status IN (?,?,?)", (new_status,po_reference.strip(),"approved","issued","partially_received"))
    return {"po_reference": po_reference, "item_code": item_code, "grn_reference": grn_reference, "recorded_by": actor}

def set_invoice_lines(invoice_id, lines, actor):
    invoice = get_invoice(invoice_id)
    if invoice["status"] not in ("pending_review", "match_exception"):
        raise ValueError("لا يمكن تعديل البنود بعد اعتماد الفاتورة أو جدولتها.")
    if not lines or len(lines) > 100:
        raise ValueError("أدخل من 1 إلى 100 بند.")
    normalized=[]
    seen_codes=set()
    for line in lines:
        code=str(line.get("item_code","")).strip()
        desc=str(line.get("description","")).strip()
        qty=float(line.get("quantity",0)); price=float(line.get("unit_price",0))
        if not code or not math.isfinite(qty) or not math.isfinite(price) or qty <= 0 or price < 0:
            raise ValueError("كل بند يحتاج رمز صنف وكمية موجبة وسعر غير سالب.")
        if code.casefold() in seen_codes: raise ValueError("رمز الصنف مكرر داخل الفاتورة؛ اجمع كمياته في بند واحد.")
        seen_codes.add(code.casefold())
        normalized.append((code,desc,qty,price,qty*price))
    with _connect() as db:
        db.execute("DELETE FROM invoice_lines WHERE invoice_id=?", (invoice_id,))
        for code,desc,qty,price,total in normalized:
            db.execute("INSERT INTO invoice_lines VALUES (?,?,?,?,?,?,?)",
                       ("IL-"+uuid.uuid4().hex[:10],invoice_id,code,desc,qty,price,total))
        _event(db,invoice_id,"lines_saved",actor,f"{len(normalized)} invoice lines")
    return match_invoice(invoice_id, actor)


def match_invoice(invoice_id, actor):
    invoice=get_invoice(invoice_id)
    with _connect() as db:
        po_header=db.execute("SELECT * FROM po_headers WHERE lower(po_reference)=lower(?)",
                             (invoice["po_reference"],)).fetchone()
        lines=db.execute("SELECT * FROM invoice_lines WHERE invoice_id=?", (invoice_id,)).fetchall()
        results=[]
        issues=[]
        po_meta = db.execute("SELECT status,tax_rate FROM finance_po_meta WHERE lower(po_reference)=lower(?)",
                             (invoice["po_reference"],)).fetchone() if db.execute(
                             "SELECT 1 FROM sqlite_master WHERE type=? AND name=?",("table","finance_po_meta")).fetchone() else None
        if not po_header or not po_meta or po_meta["status"] not in ("approved","issued","partially_received","completed"):
            issues.append("أمر الشراء غير موجود في سجل الحسابات المعتمد أو حالته لا تسمح بالمطابقة.")
        elif po_header["supplier_name"].strip().casefold() != invoice["supplier_name"].strip().casefold():
            issues.append("اسم المورد في الفاتورة لا يطابق المورد المسجل في أمر الشراء.")
        elif po_header["currency"] != invoice["currency"]:
            issues.append("عملة الفاتورة لا تطابق عملة أمر الشراء.")
        elif abs(float(po_meta["tax_rate"] or 0)-float(invoice["tax_rate"] or 0)) > 0.0001:
            issues.append("نسبة ضريبة الفاتورة لا تطابق نسبة الضريبة المعتمدة في PO.")
        for line in lines:
            po=db.execute("SELECT * FROM po_lines WHERE lower(po_reference)=lower(?) AND lower(item_code)=lower(?)",
                          (invoice["po_reference"],line["item_code"])).fetchone()
            grn=db.execute("""SELECT COALESCE(SUM(received_quantity),0) q FROM grn_lines
                WHERE lower(po_reference)=lower(?) AND lower(item_code)=lower(?)""",
                (invoice["po_reference"],line["item_code"])).fetchone()["q"]
            if not po:
                issues.append(f"لا يوجد بند PO للصنف {line['item_code']}")
                results.append({"item_code":line["item_code"],"result":"missing_po"})
                continue
            line_discount = float(po["discount_rate"] or 0) if "discount_rate" in po.keys() else 0.0
            global_discount = 0.0
            meta_exists = db.execute("SELECT 1 FROM sqlite_master WHERE type=? AND name=?", ("table","finance_po_meta")).fetchone()
            if meta_exists:
                meta = db.execute("SELECT discount_amount FROM finance_po_meta WHERE lower(po_reference)=lower(?)", (invoice["po_reference"],)).fetchone()
                if meta: global_discount = float(meta["discount_amount"] or 0)
            po_items = db.execute("SELECT * FROM po_lines WHERE lower(po_reference)=lower(?)", (invoice["po_reference"],)).fetchall()
            po_base_total = sum(float(x["quantity"])*float(x["unit_price"])*(1-(float(x["discount_rate"] or 0) if "discount_rate" in x.keys() else 0)/100) for x in po_items)
            global_factor = max(0.0,(po_base_total-global_discount)/po_base_total) if po_base_total else 1.0
            effective_po_price = float(po["unit_price"]) * (1-line_discount/100) * global_factor
            price_ok=abs(float(line["unit_price"])-effective_po_price) <= max(0.01,abs(effective_po_price)*0.005)
            prior_invoiced = db.execute("""SELECT COALESCE(SUM(il.quantity),0) q
                FROM invoice_lines il JOIN invoices i ON i.invoice_id=il.invoice_id
                WHERE lower(i.po_reference)=lower(?) AND lower(il.item_code)=lower(?)
                  AND i.invoice_id<>? AND i.status NOT IN (?,?,?)""",
                (invoice["po_reference"],line["item_code"],invoice_id,"rejected","cancelled","void")).fetchone()["q"]
            cumulative_invoiced = float(prior_invoiced) + float(line["quantity"])
            qty_po_ok=cumulative_invoiced <= float(po["quantity"])+1e-6
            qty_grn_ok=cumulative_invoiced <= float(grn)+1e-6
            currency_ok=invoice["currency"] == po["currency"]
            row={"item_code":line["item_code"],"invoice_qty":line["quantity"],
                 "prior_invoiced_qty":float(prior_invoiced),"cumulative_invoiced_qty":cumulative_invoiced,
                 "po_qty":po["quantity"],"received_qty":grn,"invoice_unit_price":line["unit_price"],
                 "po_unit_price":po["unit_price"],"po_effective_unit_price":effective_po_price,"currency":invoice["currency"],
                 "price_match":price_ok,"po_quantity_match":qty_po_ok,
                 "receipt_quantity_match":qty_grn_ok,"currency_match":currency_ok}
            results.append(row)
            if not price_ok: issues.append(f"اختلاف سعر الصنف {line['item_code']}")
            if not qty_po_ok: issues.append(f"إجمالي الكميات المفوترة يتجاوز كمية PO للصنف {line['item_code']}")
            if not qty_grn_ok: issues.append(f"إجمالي الكميات المفوترة يتجاوز الكمية المستلمة GRN للصنف {line['item_code']}")
            if not currency_ok: issues.append(f"اختلاف العملة للصنف {line['item_code']}")
        lines_total=sum(float(line["line_total"]) for line in lines)
        if lines and abs(lines_total-float(invoice["subtotal"] or invoice["total_amount"])) > max(0.05, float(invoice["total_amount"])*0.005):
            issues.append("مجموع بنود الفاتورة لا يطابق الإجمالي/الإجمالي قبل الضريبة المسجل.")
        if invoice["subtotal"] and abs(float(invoice["subtotal"])+float(invoice["tax_amount"])-float(invoice["total_amount"])) > max(0.05,float(invoice["total_amount"])*0.005):
            issues.append("الإجمالي قبل الضريبة + الضريبة لا يساوي الإجمالي النهائي.")
        expected_tax=float(invoice["subtotal"])*float(invoice["tax_rate"])/100
        if invoice["tax_rate"] and abs(expected_tax-float(invoice["tax_amount"])) > max(0.05,expected_tax*0.01):
            issues.append("قيمة الضريبة لا تتوافق مع نسبة الضريبة المسجلة.")
        matched=bool(lines) and not issues and len(results)==len(lines)
        status="matched" if matched else "match_exception"
        db.execute("UPDATE invoices SET status=? WHERE invoice_id=?", (status,invoice_id))
        _event(db,invoice_id,"three_way_match" if matched else "match_exception",actor,
               "مطابقة ناجحة" if matched else " | ".join(issues))
    return {"invoice_id":invoice_id,"status":status,"matched":matched,
            "issues":issues,"lines":results,
            "note":"المطابقة تعتمد على بيانات PO وGRN المسجلة في النظام؛ تأكد من صحتها ومصدرها."}


def review_invoice(invoice_id, action, actor, note="", reference=""):
    if action not in ("approve","reject"):
        raise ValueError("الإجراء غير صالح.")
    invoice=get_invoice(invoice_id)
    if action=="approve" and invoice["status"]!="matched":
        raise ValueError("لا يمكن الاعتماد قبل نجاح المطابقة الثلاثية.")
    if action=="reject" and invoice["status"] in ("paid","scheduled"):
        raise ValueError("لا يمكن رفض فاتورة مجدولة أو مدفوعة.")
    if action=="approve" and not reference.strip():
        raise ValueError("مرجع الاعتماد مطلوب.")
    status="approved" if action=="approve" else "rejected"
    with _connect() as db:
        db.execute("""UPDATE invoices SET status=?,review_note=?,approved_by=?,approved_at=?,
          approval_reference=? WHERE invoice_id=?""",
          (status,note[:1000],actor,_now() if action=="approve" else "",
           reference.strip() if action=="approve" else "",invoice_id))
        _event(db,invoice_id,status,actor,note,reference)
    return get_invoice(invoice_id)


def schedule_payment(invoice_id, amount, due_date, actor):
    invoice=get_invoice(invoice_id)
    if invoice["status"] not in ("approved", "scheduled"):
        raise ValueError("لا يمكن جدولة الدفع إلا لفاتورة معتمدة.")
    try:
        datetime.strptime(due_date, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("تاريخ الدفعة يجب أن يكون YYYY-MM-DD.") from exc
    if amount <= 0 or amount > invoice["total_amount"]+0.001:
        raise ValueError("مبلغ الدفعة غير صالح أو يتجاوز إجمالي الفاتورة.")
    with _connect() as db:
        existing=db.execute("SELECT COALESCE(SUM(amount),0) s FROM payment_schedule WHERE invoice_id=?",
                            (invoice_id,)).fetchone()["s"]
        if existing+amount > invoice["total_amount"]+0.001:
            raise ValueError("مجموع الدفعات المجدولة يتجاوز إجمالي الفاتورة.")
        payment_id="PAY-"+uuid.uuid4().hex[:12].upper()
        db.execute("INSERT INTO payment_schedule VALUES (?,?,?,?,?,'scheduled','',?,?)",
                   (payment_id,invoice_id,due_date,float(amount),invoice["currency"],actor,_now()))
        db.execute("UPDATE invoices SET status='scheduled' WHERE invoice_id=?", (invoice_id,))
        _event(db,invoice_id,"payment_scheduled",actor,
               f"Scheduled {amount} {invoice['currency']} for {due_date}")
    return {"payment_id":payment_id,"invoice_id":invoice_id,"amount":amount,
            "currency":invoice["currency"],"due_date":due_date,"status":"scheduled",
            "message":"جدولة فقط؛ لم يتم تنفيذ أي تحويل مالي."}


def record_payment(invoice_id, payment_reference, actor):
    invoice=get_invoice(invoice_id)
    if invoice["status"]!="scheduled" or not payment_reference.strip():
        raise ValueError("تتطلب العملية فاتورة مجدولة ومرجع دفع موثق.")
    with _connect() as db:
        total=db.execute("SELECT COALESCE(SUM(amount),0) s FROM payment_schedule WHERE invoice_id=?",
                         (invoice_id,)).fetchone()["s"]
        if abs(total-invoice["total_amount"]) > 0.01:
            raise ValueError("لا يمكن إغلاق الفاتورة كمدفوعة قبل جدولة كامل المبلغ.")
        db.execute("UPDATE payment_schedule SET status='recorded',payment_reference=? WHERE invoice_id=?",
                   (payment_reference.strip(),invoice_id))
        db.execute("UPDATE invoices SET status='paid' WHERE invoice_id=?", (invoice_id,))
        _event(db,invoice_id,"payment_recorded",actor,"تم تسجيل دفع خارجي بعد التحقق",payment_reference)
    return get_invoice(invoice_id)


def invoice_history(invoice_id):
    with _connect() as db:
        rows=db.execute("SELECT * FROM invoice_events WHERE invoice_id=? ORDER BY created_at",
                         (invoice_id,)).fetchall()
    return [dict(r) for r in rows]


def accounts_reports():
    with _connect() as db:
        outstanding=db.execute("""SELECT i.currency,
          SUM(MAX(0, i.total_amount-COALESCE(p.paid,0))) amount, COUNT(*) invoices
          FROM invoices i LEFT JOIN (
            SELECT invoice_id,SUM(amount) paid FROM payment_schedule
            WHERE status='recorded' GROUP BY invoice_id
          ) p ON p.invoice_id=i.invoice_id
          WHERE i.status NOT IN ('paid','rejected') GROUP BY i.currency""").fetchall()
        due=db.execute("""SELECT p.*,i.supplier_name,i.invoice_number FROM payment_schedule p
          JOIN invoices i ON i.invoice_id=p.invoice_id WHERE p.status='scheduled'
          ORDER BY p.due_date LIMIT 250""").fetchall()
        tax=db.execute("""SELECT currency,SUM(tax_amount) tax_total FROM invoices
          WHERE status NOT IN ('rejected') GROUP BY currency""").fetchall()
        suppliers=db.execute("""SELECT i.supplier_name,i.currency,COUNT(*) invoice_count,
          SUM(i.total_amount) total_amount,
          SUM(COALESCE(p.paid,0)) paid_amount,
          SUM(MAX(0,i.total_amount-COALESCE(p.paid,0))) outstanding_amount
          FROM invoices i LEFT JOIN (
            SELECT invoice_id,SUM(amount) paid FROM payment_schedule
            WHERE status='recorded' GROUP BY invoice_id
          ) p ON p.invoice_id=i.invoice_id
          WHERE i.status!='rejected' GROUP BY i.supplier_name,i.currency
          ORDER BY i.supplier_name""").fetchall()
    return {"outstanding_by_currency":[dict(x) for x in outstanding],
            "tax_by_currency":[dict(x) for x in tax],
            "upcoming_payments":[dict(x) for x in due],
            "supplier_summary":[dict(x) for x in suppliers]}
