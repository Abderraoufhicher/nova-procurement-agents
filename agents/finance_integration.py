"""Supplier, purchase-order, invoice and installment-payment integration.

PO imports are explicitly approved human records; generated PO drafts are never
automatically promoted to live purchase orders. Payments are recorded only after
an external bank/payment action and never executed by this module.
"""
from __future__ import annotations

import json
import math
import re
import uuid
from datetime import datetime, timezone

from agents import accounts


def _now():
    return datetime.now(timezone.utc).isoformat()


def _clean(value, label, limit=180):
    value = str(value or "").strip()
    if not value or len(value) > limit:
        raise ValueError(f"{label} مطلوب ولا يتجاوز {limit} حرفاً.")
    return value


def _init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS suppliers (
      supplier_id TEXT PRIMARY KEY, supplier_code TEXT NOT NULL UNIQUE,
      legal_name TEXT NOT NULL, contact_name TEXT NOT NULL DEFAULT '',
      email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
      address TEXT NOT NULL DEFAULT '', tax_number TEXT NOT NULL DEFAULT '',
      payment_terms TEXT NOT NULL DEFAULT '', currency TEXT NOT NULL DEFAULT 'AED',
      active INTEGER NOT NULL DEFAULT 1, created_by TEXT NOT NULL, created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE UNIQUE INDEX IF NOT EXISTS idx_suppliers_legal_name
      ON suppliers(lower(legal_name));
    CREATE TABLE IF NOT EXISTS finance_po_meta (
      po_reference TEXT PRIMARY KEY, supplier_id TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'approved', source TEXT NOT NULL DEFAULT 'manual',
      approved_by TEXT NOT NULL, approved_at TEXT NOT NULL,
      FOREIGN KEY(supplier_id) REFERENCES suppliers(supplier_id)
    );
    """)
    for table in ("invoices", "po_headers"):
        columns = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
        if "supplier_id" not in columns: db.execute(f"ALTER TABLE {table} ADD COLUMN supplier_id TEXT")
    meta_columns = {r["name"] for r in db.execute("PRAGMA table_info(finance_po_meta)")}
    if "revision_no" not in meta_columns: db.execute("ALTER TABLE finance_po_meta ADD COLUMN revision_no INTEGER NOT NULL DEFAULT 1")
    for name in ("pr_reference","quotation_reference","po_date","delivery_date","delivery_location","payment_terms","incoterms"):
        if name not in meta_columns: db.execute(f"ALTER TABLE finance_po_meta ADD COLUMN {name} TEXT NOT NULL DEFAULT \"\"")
    for name, definition in {"discount_amount":"REAL NOT NULL DEFAULT 0","shipping_cost":"REAL NOT NULL DEFAULT 0",
                             "tax_rate":"REAL NOT NULL DEFAULT 0","tax_amount":"REAL NOT NULL DEFAULT 0",
                             "grand_total":"REAL NOT NULL DEFAULT 0"}.items():
        if name not in meta_columns: db.execute(f"ALTER TABLE finance_po_meta ADD COLUMN {name} {definition}")
    line_columns = {r["name"] for r in db.execute("PRAGMA table_info(po_lines)")}
    for name in ("unit", "specification"):
        if name not in line_columns: db.execute(f"ALTER TABLE po_lines ADD COLUMN {name} TEXT NOT NULL DEFAULT \"\"")
    for name in ("discount_rate","tax_rate","line_subtotal","line_tax","line_total","overall_discount"):
        if name not in line_columns: db.execute(f"ALTER TABLE po_lines ADD COLUMN {name} REAL NOT NULL DEFAULT 0")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS purchase_order_events (
      event_id TEXT PRIMARY KEY, po_reference TEXT NOT NULL, event TEXT NOT NULL,
      actor TEXT NOT NULL, note TEXT NOT NULL, reference TEXT NOT NULL, created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_po_events_ref ON purchase_order_events(po_reference,created_at);
    CREATE TABLE IF NOT EXISTS purchase_order_revisions (
      revision_id TEXT PRIMARY KEY, po_reference TEXT NOT NULL, revision_no INTEGER NOT NULL,
      revision_reference TEXT NOT NULL, snapshot_json TEXT NOT NULL, changed_by TEXT NOT NULL,
      changed_at TEXT NOT NULL, note TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_po_revisions_ref ON purchase_order_revisions(po_reference,revision_no);
    """)
    db.commit()


def register_supplier(*, legal_name, actor, supplier_code="", contact_name="",
                      email="", phone="", address="", tax_number="",
                      payment_terms="", currency="AED"):
    legal_name = _clean(legal_name, "اسم المورد", 180)
    currency = _clean(currency, "العملة", 3).upper()
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("رمز العملة يجب أن يتكون من 3 أحرف.")
    supplier_code = (supplier_code or "").strip()
    with accounts._connect() as db:
        _init(db)
        existing = db.execute("SELECT * FROM suppliers WHERE lower(legal_name)=lower(?)", (legal_name,)).fetchone()
        code_owner = db.execute("SELECT supplier_id FROM suppliers WHERE supplier_code=?", (supplier_code,)).fetchone() if supplier_code else None
        if code_owner and (not existing or code_owner["supplier_id"] != existing["supplier_id"]):
            raise ValueError("رمز المورد مستخدم لمورد آخر.")
        if existing:
            if supplier_code and existing["supplier_code"] != supplier_code:
                raise ValueError("لا يمكن تغيير رمز المورد بعد تسجيله.")
            db.execute("""UPDATE suppliers SET contact_name=?,email=?,phone=?,address=?,
                tax_number=?,payment_terms=?,currency=?,updated_at=? WHERE supplier_id=?""",
                (contact_name.strip(), email.strip(), phone.strip(), address.strip(),
                 tax_number.strip(), payment_terms.strip(), currency, _now(), existing["supplier_id"]))
            supplier_id = existing["supplier_id"]
        else:
            supplier_code = supplier_code or "SUP-" + uuid.uuid4().hex[:8].upper()
            supplier_id = "SUP-" + uuid.uuid4().hex[:12].upper()
            db.execute("""INSERT INTO suppliers
                (supplier_id,supplier_code,legal_name,contact_name,email,phone,address,
                 tax_number,payment_terms,currency,created_by,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (supplier_id,supplier_code,legal_name,contact_name.strip(),email.strip(),
                 phone.strip(),address.strip(),tax_number.strip(),payment_terms.strip(),
                 currency,actor,_now(),_now()))
    return get_supplier(supplier_id)


def get_supplier(supplier_id):
    with accounts._connect() as db:
        _init(db)
        row = db.execute("SELECT * FROM suppliers WHERE supplier_id=?", (supplier_id,)).fetchone()
    if not row:
        raise KeyError(supplier_id)
    return dict(row)


def list_suppliers(active_only=True):
    with accounts._connect() as db:
        _init(db)
        sql = "SELECT * FROM suppliers" + (" WHERE active=1" if active_only else "") + " ORDER BY legal_name LIMIT 500"
        return [dict(r) for r in db.execute(sql).fetchall()]


def import_purchase_order(*, po_reference, supplier_id, currency, approval_reference,
                          lines, actor, source="manual", pr_reference="", quotation_reference="", po_date="", delivery_date="", delivery_location="", payment_terms="", incoterms="", discount_amount=0, shipping_cost=0, tax_rate=0):
    po_reference = _clean(po_reference, "رقم أمر الشراء", 80)
    currency = _clean(currency, "العملة", 3).upper()
    approval_reference = _clean(approval_reference, "مرجع اعتماد PO", 120)
    if not re.fullmatch(r"[A-Z]{3}", currency): raise ValueError("رمز العملة غير صالح.")
    try:
        discount_amount, shipping_cost, tax_rate = float(discount_amount), float(shipping_cost), float(tax_rate)
    except (TypeError, ValueError) as exc:
        raise ValueError("قيم الخصم والشحن والضريبة يجب أن تكون أرقاماً.") from exc
    if not all(math.isfinite(x) for x in (discount_amount, shipping_cost, tax_rate)) or min(discount_amount, shipping_cost, tax_rate) < 0 or tax_rate > 100:
        raise ValueError("الخصم أو الشحن أو الضريبة غير صالح.")
    po_date = _clean(po_date, "تاريخ PO", 10)
    try: datetime.strptime(po_date, "%Y-%m-%d")
    except ValueError as exc: raise ValueError("تاريخ PO مطلوب ويجب أن يكون YYYY-MM-DD.") from exc
    if delivery_date:
        try: datetime.strptime(delivery_date, "%Y-%m-%d")
        except ValueError as exc: raise ValueError("تاريخ التسليم يجب أن يكون YYYY-MM-DD.") from exc
    if po_date and delivery_date and delivery_date < po_date: raise ValueError("تاريخ التسليم لا يمكن أن يسبق تاريخ PO.")
    if not isinstance(lines, list) or not lines or len(lines) > 200:
        raise ValueError("يجب إدخال 1 إلى 200 بند في أمر الشراء.")
    normalized, seen = [], set()
    for line in lines:
        code = _clean(line.get("item_code"), "رمز الصنف", 80)
        if code.casefold() in seen: raise ValueError("رمز الصنف مكرر داخل أمر الشراء.")
        seen.add(code.casefold())
        qty, price = float(line.get("quantity", 0)), float(line.get("unit_price", -1))
        discount = float(line.get("discount_rate", 0))
        line_tax_rate = float(line.get("tax_rate", tax_rate))
        if qty <= 0 or price < 0 or discount < 0 or discount > 100 or line_tax_rate < 0 or line_tax_rate > 100:
            raise ValueError("كمية أو سعر أو نسبة خصم/ضريبة البند غير صالحة.")
        if abs(line_tax_rate-tax_rate) > 0.0001:
            raise ValueError("يجب أن تتطابق ضريبة جميع بنود PO مع نسبة الضريبة الرئيسية؛ الفواتير تدعم نسبة موحدة حالياً.")
        if not all(math.isfinite(x) for x in (qty, price, discount, line_tax_rate)):
            raise ValueError("قيم الكمية والسعر والخصم والضريبة يجب أن تكون أرقاماً محدودة.")
        line_subtotal = qty * price * (1 - discount / 100)
        normalized.append((code, str(line.get("description", ""))[:300], qty, price,
                           str(line.get("unit", ""))[:30], str(line.get("specification", ""))[:300],
                           discount, line_tax_rate, line_subtotal, 0.0, 0.0))
    base_subtotal = sum(x[8] for x in normalized)
    if discount_amount > base_subtotal + 1e-8: raise ValueError("الخصم الإجمالي يتجاوز قيمة البنود قبل الضريبة.")
    allocated = []
    remaining_discount = discount_amount
    for idx, item in enumerate(normalized):
        allocation = (discount_amount * item[8] / base_subtotal) if base_subtotal else 0.0
        if idx == len(normalized) - 1: allocation = remaining_discount
        remaining_discount -= allocation
        taxable = max(0.0, item[8] - allocation)
        line_tax = round(taxable * item[7] / 100, 2)
        allocated.append(item[:8] + (item[8], allocation, line_tax, round(taxable + line_tax, 2)))
    normalized = allocated
    shipping_tax = round(shipping_cost * tax_rate / 100, 2)
    with accounts._connect() as db:
        _init(db)
        supplier = db.execute("SELECT * FROM suppliers WHERE supplier_id=? AND active=1", (supplier_id,)).fetchone()
        if not supplier: raise ValueError("المورد غير موجود أو غير نشط.")
        existing = db.execute("SELECT supplier_id FROM finance_po_meta WHERE lower(po_reference)=lower(?)", (po_reference,)).fetchone()
        if existing and existing["supplier_id"] != supplier_id: raise ValueError("لا يمكن تغيير المورد لأمر شراء مسجل.")
        if existing: raise ValueError("أمر الشراء مسجل بالفعل؛ لا يمكن استبدال بياناته بعد الاعتماد.")
        pr_reference = _clean(pr_reference, "مرجع طلب الشراء PR", 100)
        pr_table = db.execute("SELECT 1 FROM sqlite_master WHERE type=? AND name=?", ("table","purchase_requests")).fetchone()
        if not pr_table: raise ValueError("يجب تحويل طلب الشراء المعتمد إلى رقم PO أولاً؛ سجل PR غير موجود.")
        pr = db.execute("SELECT status,po_reference FROM purchase_requests WHERE request_id=?", (pr_reference,)).fetchone()
        if not pr or pr["status"] != "converted_to_po":
            raise ValueError("يجب تحويل طلب الشراء المعتمد إلى رقم PO أولاً.")
        if pr["po_reference"] != po_reference:
            raise ValueError("رقم PO لا يطابق رقم الأمر المرتبط بطلب الشراء.")
        if db.execute("SELECT 1 FROM po_headers WHERE lower(po_reference)=lower(?)", (po_reference,)).fetchone():
            raise ValueError("رقم أمر الشراء مسجل مسبقاً.")
        db.execute("INSERT INTO po_headers (po_reference,supplier_name,currency,approved_reference,updated_by,updated_at,supplier_id) VALUES (?,?,?,?,?,?,?)",
                   (po_reference,supplier["legal_name"],currency,approval_reference,actor,_now(),supplier_id))
        for code, desc, qty, price, unit, specification, discount, line_tax_rate, line_subtotal, overall_discount, line_tax, line_total in normalized:
            db.execute("INSERT INTO po_lines (line_id,po_reference,item_code,description,quantity,unit_price,currency,unit,specification,discount_rate,tax_rate,line_subtotal,line_tax,line_total,overall_discount) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       ("POL-"+uuid.uuid4().hex[:10],po_reference,code,desc,qty,price,currency,unit,specification,discount,line_tax_rate,line_subtotal,line_tax,line_total,overall_discount))
        db.execute("""INSERT INTO finance_po_meta
            (po_reference,supplier_id,status,source,approved_by,approved_at,pr_reference,quotation_reference,po_date,delivery_date,delivery_location,payment_terms,incoterms,discount_amount,shipping_cost,tax_rate,tax_amount,grand_total)
            VALUES (?,?,"approved",?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (po_reference,supplier_id,source,actor,_now(),pr_reference,quotation_reference.strip(),
             po_date,delivery_date,delivery_location[:300],payment_terms[:300],incoterms[:80],
             discount_amount,shipping_cost,tax_rate,round(sum(x[10] for x in normalized)+shipping_tax,2),
             round(sum(x[11] for x in normalized)+shipping_cost+shipping_tax,2)))
        db.execute("CREATE TABLE IF NOT EXISTS purchase_order_events (event_id TEXT PRIMARY KEY, po_reference TEXT NOT NULL, event TEXT NOT NULL, actor TEXT NOT NULL, note TEXT NOT NULL, reference TEXT NOT NULL, created_at TEXT NOT NULL)")
        db.execute("INSERT INTO purchase_order_events VALUES (?,?,?,?,?,?,?)",
                   ("POEVT-"+uuid.uuid4().hex[:12],po_reference,"registered",actor,"Approved PO imported atomically",approval_reference,_now()))
    return get_purchase_order(po_reference)


def revise_purchase_order(po_reference, lines, revision_reference, actor, note=""):
    """Create a controlled PO revision before any receipt or invoice exists."""
    revision_reference = _clean(revision_reference, "مرجع تعديل PO", 120)
    note = _clean(note, "سبب تعديل PO", 1000)
    if not isinstance(lines, list) or not lines or len(lines) > 200:
        raise ValueError("يجب إدخال 1 إلى 200 بند للتعديل.")
    normalized, seen = [], set()
    for line in lines:
        code = _clean(line.get("item_code"), "رمز الصنف", 80)
        if code.casefold() in seen: raise ValueError("رمز الصنف مكرر داخل التعديل.")
        seen.add(code.casefold())
        qty, price = float(line.get("quantity", 0)), float(line.get("unit_price", -1))
        discount = float(line.get("discount_rate",0))
        tax_rate = float(line["tax_rate"]) if line.get("tax_rate") not in (None,"") else None
        if qty <= 0 or price < 0 or discount < 0 or discount > 100 or (tax_rate is not None and (tax_rate < 0 or tax_rate > 100)):
            raise ValueError("كمية أو سعر أو نسبة خصم/ضريبة البند غير صالحة.")
        numeric_values = (qty,price,discount) if tax_rate is None else (qty,price,discount,tax_rate)
        if not all(math.isfinite(x) for x in numeric_values):
            raise ValueError("قيم الكمية والسعر والخصم والضريبة يجب أن تكون أرقاماً محدودة.")
        subtotal = qty * price * (1-discount/100)
        normalized.append((code,str(line.get("description",""))[:300],qty,price,
                           str(line.get("unit",""))[:30],str(line.get("specification",""))[:300],
                           discount,tax_rate,subtotal,0.0,0.0))
    with accounts._connect() as db:
        _init(db)
        head = db.execute("SELECT * FROM po_headers WHERE lower(po_reference)=lower(?)", (po_reference,)).fetchone()
        meta = db.execute("SELECT * FROM finance_po_meta WHERE lower(po_reference)=lower(?)", (po_reference,)).fetchone()
        if not head or not meta: raise KeyError(po_reference)
        if db.execute("SELECT 1 FROM grn_lines WHERE lower(po_reference)=lower(?) LIMIT 1",(po_reference,)).fetchone():
            raise ValueError("لا يمكن تعديل PO بعد تسجيل أي استلام GRN؛ استخدم إجراء تغيير منفصل موثق.")
        if db.execute("SELECT 1 FROM invoices WHERE lower(po_reference)=lower(?) LIMIT 1",(po_reference,)).fetchone():
            raise ValueError("لا يمكن تعديل PO بعد تسجيل فاتورة مرتبطة به؛ يجب معالجة الفاتورة أولاً.")
        if meta["status"] not in ("approved","issued"): raise ValueError("حالة PO لا تسمح بالتعديل.")
        normalized = [item[:7] + (float(meta["tax_rate"] or 0) if item[7] is None else item[7],) + item[8:] for item in normalized]
        if any(abs(x[7]-float(meta["tax_rate"] or 0)) > 0.0001 for x in normalized):
            raise ValueError("يجب أن تتطابق ضريبة جميع بنود PO المعدل مع نسبة الضريبة الرئيسية.")
        base_subtotal = sum(x[8] for x in normalized)
        global_discount = float(meta["discount_amount"] or 0)
        if global_discount > base_subtotal + 1e-8: raise ValueError("الخصم المسجل يتجاوز قيمة البنود بعد التعديل.")
        remaining_discount = global_discount
        allocated = []
        for idx, item in enumerate(normalized):
            allocation = global_discount * item[8] / base_subtotal if base_subtotal else 0.0
            if idx == len(normalized)-1: allocation = remaining_discount
            remaining_discount -= allocation
            taxable = max(0.0,item[8]-allocation)
            line_tax = round(taxable*item[7]/100,2)
            allocated.append(item[:8]+(item[8],allocation,line_tax,round(taxable+line_tax,2)))
        normalized = allocated
        shipping_tax = round(float(meta["shipping_cost"] or 0)*float(meta["tax_rate"] or 0)/100,2)
        if db.execute("SELECT 1 FROM purchase_order_revisions WHERE lower(po_reference)=lower(?) AND lower(revision_reference)=lower(?)",(po_reference,revision_reference)).fetchone():
            raise ValueError("مرجع تعديل PO مستخدم مسبقاً.")
        old_lines = [dict(x) for x in db.execute("SELECT * FROM po_lines WHERE lower(po_reference)=lower(?)",(po_reference,)).fetchall()]
        snapshot = json.dumps({"header":dict(head),"meta":dict(meta),"lines":old_lines},ensure_ascii=False,default=str)
        next_revision = int(meta["revision_no"] or 1) + 1
        db.execute("CREATE TABLE IF NOT EXISTS purchase_order_revisions (revision_id TEXT PRIMARY KEY, po_reference TEXT NOT NULL, revision_no INTEGER NOT NULL, revision_reference TEXT NOT NULL, snapshot_json TEXT NOT NULL, changed_by TEXT NOT NULL, changed_at TEXT NOT NULL, note TEXT NOT NULL)")
        db.execute("INSERT INTO purchase_order_revisions VALUES (?,?,?,?,?,?,?,?)",
            ("POREV-"+uuid.uuid4().hex[:12],po_reference,next_revision,revision_reference,snapshot,actor,_now(),str(note)[:1000]))
        db.execute("DELETE FROM po_lines WHERE lower(po_reference)=lower(?)",(po_reference,))
        for code,desc,qty,price,unit,spec,discount,tax_rate,subtotal,overall_discount,tax,line_total in normalized:
            db.execute("INSERT INTO po_lines (line_id,po_reference,item_code,description,quantity,unit_price,currency,unit,specification,discount_rate,tax_rate,line_subtotal,line_tax,line_total,overall_discount) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("POL-"+uuid.uuid4().hex[:10],po_reference,code,desc,qty,price,head["currency"],unit,spec,discount,tax_rate,subtotal,tax,line_total,overall_discount))
        new_subtotal = sum(x[8] for x in normalized)
        new_tax = round(sum(x[10] for x in normalized)+shipping_tax,2)
        new_total = round(sum(x[11] for x in normalized)+float(meta["shipping_cost"] or 0)+shipping_tax,2)
        db.execute("UPDATE finance_po_meta SET revision_no=?,tax_amount=?,grand_total=? WHERE po_reference=?",
                   (next_revision,new_tax,new_total,head["po_reference"]))
        db.execute("INSERT INTO purchase_order_events VALUES (?,?,?,?,?,?,?)",
            ("POEVT-"+uuid.uuid4().hex[:12],head["po_reference"],"revised",actor,str(note)[:1000],revision_reference,_now()))
    return get_purchase_order(po_reference)

def purchase_order_history(po_reference):
    with accounts._connect() as db:
        _init(db)
        exists = db.execute("SELECT 1 FROM po_headers WHERE lower(po_reference)=lower(?)",(po_reference,)).fetchone()
        if not exists: raise KeyError(po_reference)
        rows = db.execute("SELECT * FROM purchase_order_events WHERE lower(po_reference)=lower(?) ORDER BY created_at",(po_reference,)).fetchall()
        revisions_table = db.execute("SELECT 1 FROM sqlite_master WHERE type=? AND name=?",("table","purchase_order_revisions")).fetchone()
        revisions = db.execute("SELECT revision_no,revision_reference,changed_by,changed_at,note FROM purchase_order_revisions WHERE lower(po_reference)=lower(?) ORDER BY revision_no",(po_reference,)).fetchall() if revisions_table else []
    return {"events":[dict(x) for x in rows],"revisions":[dict(x) for x in revisions]}
def get_purchase_order(po_reference):
    with accounts._connect() as db:
        _init(db)
        head = db.execute("""SELECT h.*,m.status po_status,m.source,m.approved_by,m.approved_at,m.pr_reference,m.quotation_reference,m.po_date,m.delivery_date,m.delivery_location,m.payment_terms,m.incoterms,m.revision_no,m.discount_amount,m.shipping_cost,m.tax_rate,m.tax_amount,m.grand_total,
            s.supplier_code,s.legal_name supplier_legal_name,s.email supplier_email,
            s.phone supplier_phone,s.tax_number supplier_tax_number
            FROM po_headers h JOIN finance_po_meta m ON m.po_reference=h.po_reference
            JOIN suppliers s ON s.supplier_id=m.supplier_id
            WHERE lower(h.po_reference)=lower(?)""", (po_reference,)).fetchone()
        if not head:
            raise KeyError(po_reference)
        lines = db.execute("SELECT * FROM po_lines WHERE lower(po_reference)=lower(?) ORDER BY item_code",
                           (po_reference,)).fetchall()
    result = dict(head)
    result["lines"] = [dict(x) for x in lines]
    result["po_subtotal"] = round(sum(float(x["line_subtotal"] or (float(x["quantity"])*float(x["unit_price"]))) for x in lines) - float(result.get("discount_amount") or 0), 2)
    result["po_tax_total"] = round(float(result.get("tax_amount") or 0), 2)
    result["po_total"] = round(float(result.get("grand_total") or (result["po_subtotal"] + result["po_tax_total"] + float(result.get("shipping_cost") or 0))), 2)
    return result


def list_purchase_orders():
    with accounts._connect() as db:
        _init(db)
        rows = db.execute("""SELECT h.po_reference,h.supplier_name,h.currency,h.approved_reference,
            m.status,m.source,m.approved_by,m.approved_at,m.pr_reference,m.revision_no,m.discount_amount,m.shipping_cost,m.tax_rate,m.tax_amount,m.grand_total,s.supplier_id,s.supplier_code
            FROM po_headers h JOIN finance_po_meta m ON m.po_reference=h.po_reference
            JOIN suppliers s ON s.supplier_id=m.supplier_id ORDER BY m.approved_at DESC LIMIT 500""").fetchall()
    return [dict(r) for r in rows]


def link_invoice_to_po(invoice_id, actor):
    invoice = accounts.get_invoice(invoice_id)
    with accounts._connect() as db:
        _init(db)
        po = db.execute("""SELECT h.*,m.supplier_id,m.status po_status,m.tax_rate po_tax_rate,s.legal_name
            FROM po_headers h JOIN finance_po_meta m ON m.po_reference=h.po_reference
            JOIN suppliers s ON s.supplier_id=m.supplier_id
            WHERE lower(h.po_reference)=lower(?)""", (invoice["po_reference"],)).fetchone()
        if not po:
            raise ValueError("أمر الشراء غير موجود في سجل أوامر الشراء المعتمدة.")
        if po["po_status"] not in ("approved", "issued", "partially_received", "completed"):
            raise ValueError("أمر الشراء ليس معتمداً.")
        if po["legal_name"].casefold() != invoice["supplier_name"].strip().casefold():
            raise ValueError("المورد في الفاتورة لا يطابق المورد المرتبط بأمر الشراء.")
        if po["currency"] != invoice["currency"]:
            raise ValueError("عملة الفاتورة لا تطابق عملة أمر الشراء.")
        if abs(float(po["po_tax_rate"] or 0)-float(invoice["tax_rate"] or 0)) > 0.0001:
            raise ValueError("نسبة ضريبة الفاتورة لا تطابق نسبة الضريبة المعتمدة في PO.")
        db.execute("UPDATE invoices SET supplier_id=? WHERE invoice_id=?",
                   (po["supplier_id"],invoice_id))
        accounts._event(db,invoice_id,"supplier_po_linked",actor,
                        "تم ربط الفاتورة بالمورد الرئيسي وأمر الشراء",invoice["po_reference"])
    return {"invoice_id":invoice_id,"po_reference":invoice["po_reference"],
            "supplier_id":po["supplier_id"],"supplier_name":po["legal_name"],"linked":True}


def schedule_installment(invoice_id, amount, due_date, actor):
    invoice = accounts.get_invoice(invoice_id)
    if invoice["status"] not in ("approved","scheduled","partially_paid"):
        raise ValueError("لا يمكن جدولة دفعة إلا لفاتورة معتمدة.")
    try:
        datetime.strptime(due_date, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("تاريخ الدفعة يجب أن يكون YYYY-MM-DD.") from exc
    amount = float(amount)
    if amount <= 0:
        raise ValueError("مبلغ الدفعة يجب أن يكون أكبر من صفر.")
    with accounts._connect() as db:
        _init(db)
        totals = db.execute("""SELECT
            COALESCE(SUM(CASE WHEN status IN ('scheduled','recorded') THEN amount ELSE 0 END),0) committed,
            COALESCE(SUM(CASE WHEN status='recorded' THEN amount ELSE 0 END),0) paid
            FROM payment_schedule WHERE invoice_id=?""",(invoice_id,)).fetchone()
        remaining = float(invoice["total_amount"]) - float(totals["committed"])
        if amount > remaining + 0.001:
            raise ValueError(f"مبلغ الدفعة يتجاوز الرصيد المتاح ({max(0,remaining):.2f} {invoice['currency']}).")
        payment_id = "PAY-" + uuid.uuid4().hex[:12].upper()
        db.execute("""INSERT INTO payment_schedule
            (payment_id,invoice_id,due_date,amount,currency,status,payment_reference,recorded_by,recorded_at)
            VALUES (?,?,?,?,?,'scheduled','',?,?)""",
            (payment_id,invoice_id,due_date,amount,invoice["currency"],actor,_now()))
        status = "partially_paid" if float(totals["paid"]) > 0 else "scheduled"
        db.execute("UPDATE invoices SET status=? WHERE invoice_id=?",(status,invoice_id))
        accounts._event(db,invoice_id,"payment_scheduled",actor,
            f"Scheduled installment {amount} {invoice['currency']} for {due_date}",payment_id)
    return {"payment_id":payment_id,"invoice_id":invoice_id,"amount":amount,
            "currency":invoice["currency"],"due_date":due_date,"status":"scheduled",
            "message":"جدولة فقط؛ لم يتم تنفيذ أي تحويل مالي."}


def record_installment(payment_id, payment_reference, actor):
    payment_reference = _clean(payment_reference,"مرجع الدفع الخارجي",160)
    with accounts._connect() as db:
        _init(db)
        payment = db.execute("SELECT * FROM payment_schedule WHERE payment_id=?",
                             (payment_id,)).fetchone()
        if not payment:
            raise KeyError(payment_id)
        if payment["status"] != "scheduled":
            raise ValueError("هذه الدفعة ليست في حالة مجدولة.")
        db.execute("""UPDATE payment_schedule SET status='recorded',payment_reference=?,
            recorded_by=?,recorded_at=? WHERE payment_id=?""",
            (payment_reference,actor,_now(),payment_id))
        totals = db.execute("""SELECT i.total_amount,
            COALESCE(SUM(CASE WHEN p.status='recorded' THEN p.amount ELSE 0 END),0) paid
            FROM invoices i LEFT JOIN payment_schedule p ON p.invoice_id=i.invoice_id
            WHERE i.invoice_id=? GROUP BY i.invoice_id""",(payment["invoice_id"],)).fetchone()
        status = "paid" if float(totals["paid"]) >= float(totals["total_amount"])-0.01 else "partially_paid"
        db.execute("UPDATE invoices SET status=? WHERE invoice_id=?",(status,payment["invoice_id"]))
        accounts._event(db,payment["invoice_id"],"installment_recorded",actor,
                        f"Recorded installment {payment['amount']} {payment['currency']}",
                        payment_reference)
    return {"payment_id":payment_id,"invoice_id":payment["invoice_id"],
            "amount":payment["amount"],"currency":payment["currency"],
            "status":"recorded","invoice_status":status,
            "message":"تم تسجيل مرجع دفع خارجي فقط؛ لم ينفذ النظام أي تحويل."}


def payment_overview(invoice_id=""):
    with accounts._connect() as db:
        _init(db)
        where, params = ("WHERE p.invoice_id=?", (invoice_id,)) if invoice_id else ("",())
        rows = db.execute(f"""SELECT p.*,i.invoice_number,i.supplier_name,i.po_reference,
            i.total_amount invoice_total FROM payment_schedule p
            JOIN invoices i ON i.invoice_id=p.invoice_id {where}
            ORDER BY p.due_date,p.recorded_at""",params).fetchall()
        result=[]
        for row in rows:
            item=dict(row)
            sums=db.execute("""SELECT
                COALESCE(SUM(CASE WHEN status='recorded' THEN amount ELSE 0 END),0) paid,
                COALESCE(SUM(CASE WHEN status='scheduled' THEN amount ELSE 0 END),0) scheduled
                FROM payment_schedule WHERE invoice_id=?""",(row["invoice_id"],)).fetchone()
            item["paid_total"]=float(sums["paid"])
            item["scheduled_total"]=float(sums["scheduled"])
            item["balance_remaining"]=max(0.0,float(row["invoice_total"])-item["paid_total"])
            result.append(item)
    return result
