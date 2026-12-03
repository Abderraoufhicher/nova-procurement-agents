"""NOVA administration: role dashboards, purchase requests, audit, alerts, Excel and encrypted backups."""
from __future__ import annotations

import hashlib
import io
import json
import os
import secrets
import shutil
import sqlite3
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from agents import accounts, finance_integration

MAGIC = b"NOVA-ENCRYPTED-BACKUP-V1\0"
ROLES = {"purchase_officer", "purchase_manager", "accounts_clerk", "accounts_manager", "procurement_viewer"}
PR_STATUSES = {"submitted", "under_review", "approved", "rejected", "converted_to_po"}


def now():
    return datetime.now(timezone.utc).isoformat()


def _init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS purchase_requests (
      request_id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,
      department TEXT NOT NULL, quantity REAL NOT NULL, unit TEXT NOT NULL,
      needed_by TEXT NOT NULL, status TEXT NOT NULL, supplier_hint TEXT NOT NULL DEFAULT '',
      po_reference TEXT NOT NULL DEFAULT '', created_by TEXT NOT NULL,
      created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_pr_status ON purchase_requests(status,needed_by);
    CREATE TABLE IF NOT EXISTS purchase_request_events (
      event_id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL,
      occurred_at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
      note TEXT NOT NULL DEFAULT '', reference TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS idx_pr_events ON purchase_request_events(request_id,event_id);
    CREATE TABLE IF NOT EXISTS workspace_audit (
      event_id INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL,
      actor TEXT NOT NULL, role TEXT NOT NULL, method TEXT NOT NULL,
      path TEXT NOT NULL, status_code INTEGER NOT NULL, entity_id TEXT NOT NULL DEFAULT ''
    );
    """)
    db.commit()


def record_event(actor, role, method, path, status_code, entity_id=""):
    try:
        with accounts._connect() as db:
            _init(db)
            db.execute("""INSERT INTO workspace_audit
                (occurred_at,actor,role,method,path,status_code,entity_id)
                VALUES (?,?,?,?,?,?,?)""",
                (now(), str(actor or "anonymous")[:80], str(role or "")[:40],
                 str(method)[:10], str(path)[:240], int(status_code), str(entity_id)[:120]))
        return True
    except Exception:
        return False


def list_users():
    with accounts._connect() as db:
        _init(db)
        return [dict(r) for r in db.execute(
            "SELECT username,role,active,created_at FROM accounts_users ORDER BY created_at DESC"
        ).fetchall()]


def update_user(username, *, role=None, active=None, actor):
    username = str(username).strip().lower()
    if not username:
        raise ValueError("اسم المستخدم مطلوب.")
    if role is not None and role not in ROLES:
        raise ValueError("الدور غير صالح.")
    with accounts._connect() as db:
        _init(db)
        row = db.execute("SELECT username,role,active FROM accounts_users WHERE username=?", (username,)).fetchone()
        if not row:
            raise KeyError(username)
        if username == actor and active is False:
            raise ValueError("لا يمكنك تعطيل حسابك الحالي.")
        if row["role"] == "accounts_manager" and (active is False or (role is not None and role != "accounts_manager")):
            count = db.execute("SELECT COUNT(*) FROM accounts_users WHERE role='accounts_manager' AND active=1").fetchone()[0]
            if count <= 1:
                raise ValueError("يجب الإبقاء على مدير حسابات نشط واحد على الأقل.")
        db.execute("UPDATE accounts_users SET role=COALESCE(?,role), active=COALESCE(?,active) WHERE username=?",
                   (role, None if active is None else int(bool(active)), username))
        result = db.execute("SELECT username,role,active,created_at FROM accounts_users WHERE username=?", (username,)).fetchone()
    return dict(result)


def create_purchase_request(data, actor):
    title = str(data.get("title", "")).strip()
    department = str(data.get("department", "")).strip()
    unit = str(data.get("unit", "")).strip()
    description = str(data.get("description", "")).strip()
    supplier_hint = str(data.get("supplier_hint", "")).strip()
    needed_by = str(data.get("needed_by", "")).strip()
    try:
        qty = float(data.get("quantity", 0))
        date.fromisoformat(needed_by)
    except (TypeError, ValueError) as exc:
        raise ValueError("الكمية أو تاريخ الحاجة غير صالح.") from exc
    if not title or not department or not unit or qty <= 0 or qty > 1e12:
        raise ValueError("العنوان والقسم والوحدة وكمية موجبة مطلوبة.")
    if len(title) > 180 or len(description) > 2000 or len(department) > 100:
        raise ValueError("تجاوز أحد الحقول الحد المسموح.")
    rid = "PR-" + secrets.token_hex(6).upper()
    with accounts._connect() as db:
        _init(db)
        db.execute("""INSERT INTO purchase_requests
            (request_id,title,description,department,quantity,unit,needed_by,status,
             supplier_hint,created_by,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,'submitted',?,?,?,?)""",
            (rid,title,description,department,qty,unit,needed_by,supplier_hint[:180],actor,now(),now()))
        db.execute("""INSERT INTO purchase_request_events
            (request_id,occurred_at,actor,action,note,reference)
            VALUES (?,?,?,?,?,?)""",(rid,now(),actor,"submitted",description[:500],""))
    return get_purchase_request(rid)


def get_purchase_request(request_id):
    with accounts._connect() as db:
        _init(db)
        row = db.execute("SELECT * FROM purchase_requests WHERE request_id=?", (request_id,)).fetchone()
    if not row:
        raise KeyError(request_id)
    return dict(row)


def list_purchase_requests(status="", limit=500):
    limit = max(1, min(int(limit), 1000))
    with accounts._connect() as db:
        _init(db)
        if status:
            rows = db.execute("SELECT * FROM purchase_requests WHERE status=? ORDER BY created_at DESC LIMIT ?",
                              (status,limit)).fetchall()
        else:
            rows = db.execute("SELECT * FROM purchase_requests ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def review_purchase_request(request_id, action, actor, note="", po_reference=""):
    mapping = {"review": "under_review", "approve": "approved", "reject": "rejected", "convert": "converted_to_po"}
    if action not in mapping:
        raise ValueError("الإجراء غير صالح.")
    if action == "convert" and not str(po_reference).strip():
        raise ValueError("رقم أمر الشراء مطلوب عند التحويل.")
    with accounts._connect() as db:
        _init(db)
        row = db.execute("SELECT * FROM purchase_requests WHERE request_id=?", (request_id,)).fetchone()
        if not row:
            raise KeyError(request_id)
        if row["status"] in {"rejected", "converted_to_po"}:
            raise ValueError("لا يمكن تعديل طلب مرفوض أو محوّل.")
        if action == "approve" and row["status"] not in {"submitted", "under_review"}:
            raise ValueError("حالة الطلب لا تسمح بالاعتماد.")
        if action == "convert" and row["status"] != "approved":
            raise ValueError("يجب اعتماد طلب الشراء قبل تحويله إلى PO.")
        db.execute("""UPDATE purchase_requests SET status=?,po_reference=?,updated_at=?
            WHERE request_id=?""", (mapping[action], str(po_reference).strip(), now(), request_id))
        db.execute("""INSERT INTO purchase_request_events
            (request_id,occurred_at,actor,action,note,reference)
            VALUES (?,?,?,?,?,?)""",(request_id,now(),actor,action,str(note)[:500],str(po_reference)[:120]))
    record_event(actor, "purchase_manager", "POST", "/api/admin/purchase-requests/review", 200, request_id)
    return get_purchase_request(request_id)


def dashboard(role):
    invoices = accounts.list_invoices()
    prs = list_purchase_requests()
    today = date.today()
    overdue_invoices = [x for x in invoices if x.get("status") not in ("rejected","paid")
                        and x.get("due_date") and x["due_date"] < today.isoformat()]
    pending = [x for x in invoices if x.get("status") in ("pending_review","matched","match_exception")]
    due_soon = [x for x in invoices if x.get("status") not in ("rejected","paid")
                and x.get("due_date") and today.isoformat() <= x["due_date"] <= (today + timedelta(days=7)).isoformat()]
    overdue_pr = [x for x in prs if x["status"] not in ("rejected","converted_to_po")
                  and x["needed_by"] < today.isoformat()]
    alerts = []
    for x in overdue_invoices:
        alerts.append({"type":"overdue_invoice","reference":x["invoice_number"],"message":f"فاتورة متأخرة: {x['invoice_number']} — {x['supplier_name']} — {x['due_date']}"})
    for x in pending:
        label = "فاتورة بها استثناء مطابقة" if x.get("status") == "match_exception" else "فاتورة بانتظار المراجعة"
        alerts.append({"type":"invoice_approval","reference":x["invoice_id"],"message":f"{label}: {x['invoice_number']} — {x['supplier_name']}"})
    for x in due_soon:
        alerts.append({"type":"invoice_due_soon","reference":x["invoice_id"],"message":f"فاتورة تقترب من الاستحقاق: {x['invoice_number']} — {x['due_date']}"})
    for x in overdue_pr:
        alerts.append({"type":"overdue_purchase_request","reference":x["request_id"],"message":f"طلب شراء تجاوز تاريخ الحاجة: {x['title']} — {x['needed_by']}"})
    if role in ("purchase_officer","purchase_manager","procurement_viewer"):
        visible_prs = prs
        return {"role":role,"purchase_requests_total":len(prs),
                "open_purchase_requests":sum(x["status"] in ("submitted","under_review") for x in prs),
                "approved_purchase_requests":sum(x["status"]=="approved" for x in prs),
                "overdue_purchase_requests":len(overdue_pr),"alerts":alerts,
                "recent_purchase_requests":prs[:30]}
    reports = accounts.accounts_reports()
    result = {"role":role,"invoices_total":len(invoices),
              "pending_invoices":len(pending),"overdue_invoices":len(overdue_invoices),
              "alerts":alerts,"financial_reports":reports,"recent_invoices":invoices[:30],
              "purchase_requests_total":len(prs)}
    if role == "accounts_manager":
        result.update({
            "open_purchase_requests":sum(x["status"] in ("submitted","under_review") for x in prs),
            "approved_purchase_requests":sum(x["status"]=="approved" for x in prs),
            "overdue_purchase_requests":len(overdue_pr),
            "recent_purchase_requests":prs[:30],
        })
    return result


def purchase_request_history(request_id):
    with accounts._connect() as db:
        _init(db)
        if not db.execute("SELECT 1 FROM purchase_requests WHERE request_id=?", (request_id,)).fetchone():
            raise KeyError(request_id)
        rows=db.execute("""SELECT event_id,request_id,occurred_at,actor,action,note,reference
            FROM purchase_request_events WHERE request_id=? ORDER BY event_id""",(request_id,)).fetchall()
    return [dict(r) for r in rows]


def audit_events(limit=500):
    limit=max(1,min(int(limit),2000))
    with accounts._connect() as db:
        _init(db)
        return [dict(r) for r in db.execute(
            "SELECT * FROM workspace_audit ORDER BY event_id DESC LIMIT ?",(limit,)
        ).fetchall()]


def _rows(table, query, params=()):
    with accounts._connect() as db:
        _init(db)
        return [dict(r) for r in db.execute(query,params).fetchall()]


def build_excel(role="accounts_manager"):
    wb=Workbook()
    wb.remove(wb.active)
    datasets = [
      ("Purchase Requests", "SELECT * FROM purchase_requests ORDER BY created_at DESC"),
      ("PR History", "SELECT * FROM purchase_request_events ORDER BY event_id DESC"),
      ("Invoices", "SELECT invoice_id,supplier_name,invoice_number,po_reference,invoice_date,due_date,currency,subtotal,tax_amount,tax_rate,total_amount,status,uploaded_at,uploaded_by,approved_by,approval_reference FROM invoices ORDER BY uploaded_at DESC"),
      ("Purchase Orders", "SELECT h.*,m.status AS finance_status,m.approved_by,m.approved_at,m.pr_reference,m.quotation_reference,m.po_date,m.delivery_date,m.delivery_location,m.payment_terms,m.incoterms,m.revision_no,m.discount_amount,m.shipping_cost,m.tax_rate,m.tax_amount,m.grand_total FROM po_headers h LEFT JOIN finance_po_meta m ON m.po_reference=h.po_reference ORDER BY h.updated_at DESC"),
      ("Suppliers", "SELECT supplier_id,supplier_code,legal_name,contact_name,email,phone,tax_number,payment_terms,currency,active,created_at FROM suppliers ORDER BY legal_name"),
      ("Payments", "SELECT payment_id,invoice_id,due_date,amount,currency,status,payment_reference,recorded_by,recorded_at FROM payment_schedule ORDER BY due_date"),
      ("Invoice Lines", "SELECT line_id,invoice_id,item_code,description,quantity,unit_price,line_total FROM invoice_lines"),
      ("GRN Lines", "SELECT grn_line_id,po_reference,item_code,received_quantity,grn_reference,received_date FROM grn_lines"),
      ("PO Lines", "SELECT line_id,po_reference,item_code,description,quantity,unit_price,currency,unit,specification,discount_rate,tax_rate,line_subtotal,line_tax,line_total,overall_discount FROM po_lines"),
      ("PO History", "SELECT * FROM purchase_order_events ORDER BY created_at DESC"),
      ("PO Revisions", "SELECT revision_no,po_reference,revision_reference,changed_by,changed_at,note FROM purchase_order_revisions ORDER BY changed_at DESC"),
      ("Audit", "SELECT * FROM workspace_audit ORDER BY event_id DESC"),
      ("Invoice History", "SELECT * FROM invoice_events ORDER BY created_at DESC")
    ]
    if role in ("purchase_officer", "purchase_manager"):
        datasets = [x for x in datasets if x[0] in ("Purchase Requests", "PR History", "Purchase Orders", "Suppliers", "PO Lines", "PO History", "PO Revisions")]
    elif role == "procurement_viewer":
        datasets = [x for x in datasets if x[0] in ("Purchase Requests", "PR History", "Purchase Orders", "PO Lines", "PO History", "PO Revisions")]
    with accounts._connect() as db:
        _init(db)
        finance_integration._init(db)
        for sheet,sql in datasets:
            ws=wb.create_sheet(sheet[:31])
            try:
                cur=db.execute(sql)
                headers=[x[0] for x in cur.description]
                ws.append(headers)
                for row in cur.fetchall():
                    ws.append([v.isoformat() if hasattr(v,"isoformat") else v for v in row])
            except sqlite3.OperationalError:
                ws.append(["غير متاح في قاعدة البيانات الحالية"])
            ws.freeze_panes="A2"
            ws.auto_filter.ref=ws.dimensions
            for cell in ws[1]:
                cell.font=Font(bold=True,color="FFFFFF")
                cell.fill=PatternFill("solid",fgColor="243447")
            for col in ws.columns:
                letter=col[0].column_letter
                width=min(42,max(12,max((len(str(c.value or "")) for c in col[:200]),default=10)+2))
                ws.column_dimensions[letter].width=width
    out=io.BytesIO()
    wb.save(out)
    return out.getvalue()


def create_encrypted_backup():
    secret=os.getenv("NOVA_BACKUP_ENCRYPTION_KEY","")
    if len(secret)<32:
        raise RuntimeError("يجب ضبط NOVA_BACKUP_ENCRYPTION_KEY (32 حرفاً عشوائياً على الأقل) في Secrets.")
    data_dir=Path(os.getenv("NOVA_ACCOUNTS_DATA_DIR","data/accounts"))
    db_path=Path(os.getenv("NOVA_ACCOUNTS_DB_PATH",str(data_dir/"accounts.sqlite3")))
    if not db_path.exists():
        raise RuntimeError("قاعدة بيانات الحسابات غير موجودة؛ لا توجد بيانات لنسخها.")
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        # SQLite online backup avoids copying a partially written database.
        snap=io.BytesIO()
        src=sqlite3.connect(db_path)
        dst=sqlite3.connect(":memory:")
        src.backup(dst)
        dst.serialize()
        dst_blob=dst.serialize()
        dst.close();src.close()
        z.writestr("accounts.sqlite3",dst_blob)
        if data_dir.exists():
            for p in data_dir.iterdir():
                if p.is_file() and p.name!="accounts.sqlite3":
                    z.write(p, "accounts_files/"+p.name)
        audit_path=Path(os.getenv("NOVA_AUDIT_DB_PATH","data/nova_audit.sqlite3"))
        if audit_path.exists():
            z.write(audit_path,"nova_audit.sqlite3")
        z.writestr("backup_manifest.json",json.dumps({
            "created_at":now(),"format":1,"database":"accounts.sqlite3",
            "documents_included":True,"encryption":"AES-256-GCM"
        },ensure_ascii=False))
    nonce=secrets.token_bytes(12)
    key=hashlib.sha256(secret.encode()).digest()
    encrypted=AESGCM(key).encrypt(nonce,archive.getvalue(),MAGIC)
    return MAGIC+nonce+encrypted


def decrypt_backup(blob):
    secret=os.getenv("NOVA_BACKUP_ENCRYPTION_KEY","")
    if len(secret)<32 or not blob.startswith(MAGIC) or len(blob)<len(MAGIC)+13:
        raise ValueError("النسخة الاحتياطية أو مفتاح التشفير غير صالح.")
    nonce=blob[len(MAGIC):len(MAGIC)+12]
    key=hashlib.sha256(secret.encode()).digest()
    return AESGCM(key).decrypt(nonce,blob[len(MAGIC)+12:],MAGIC)
