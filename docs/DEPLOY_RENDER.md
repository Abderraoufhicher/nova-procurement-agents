# نشر فريق الوكلاء الستة + الجسر على Render (دليل نشر فعلي)

## ماذا سينشر هذا الملف؟
`render.yaml` في جذر المستودع ينشر خدمتين:

1. **nova-agents-bridge** (web service): `uvicorn agents.api_bridge:app --host 0.0.0.0 --port $PORT` — هذه هي القناة التي يستدعيها `app/procurement/agent_control.py` في منصة NOVA عبر `POST /api/tasks/{task}` و `POST /api/rfq-team/start` مع `Authorization: Bearer <PROCUREMENT_AGENT_GATEWAY_TOKEN>`.
2. **nova-agents-team** (worker): يشغّل `python agents/run_procurement_team.py` — الوكلاء الستة (Procurement Manager، Quotation Analysis، Negotiation، Purchase Orders، Supplier Follow-up، Inventory & Demand Forecasting) في وضع Agentverse Mailbox.

## خطوات النشر (من لوحة Render — تتطلب صلاحيتك)
1. Render → **New → Blueprint** → اختر المستودع `AbderraoufHicher/nova-procurement-agents` → سيتعرف على `render.yaml` تلقائيًا.
2. املأ كل متغير معلّم `sync: false` بالقيم الحقيقية الخاصة بك:
   - `NOVA_API_TOKEN`: توكن JWT صالح من `POST /auth/login` على `https://nova-api-xpv0.onrender.com` لمستخدم عضو فعّال في شركة.
   - `NOVA_BRIDGE_API_TOKEN`: سر عشوائي (32+ حرفًا) — هذا نفس قيمة `PROCUREMENT_AGENT_GATEWAY_TOKEN` في منصة NOVA.
   - بذور الوكلاء الستة (`NOVA_*_SEED`) وعناوينهم (`NOVA_*_ADDRESS` بعد تسجيلها على Agentverse Mailbox).
   - أسرار `NOVA_ACCOUNTS_*` و `NOVA_BACKUP_ENCRYPTION_KEY` و `NOVA_SMOKE_TEST_SEED`.
3. اضغط **Apply** وانتظر اكتمال النشر.

## الربط من جهة منصة NOVA (على Render أيضًا)
في خدمة `nova-api` → Environment:
```
PROCUREMENT_AGENT_GATEWAY_URL=https://<رابط nova-agents-bridge بعد النشر>
PROCUREMENT_AGENT_GATEWAY_TOKEN=<نفس قيمة NOVA_BRIDGE_API_TOKEN>
```
ثم **Deploy** لخدمة nova-api.

## التحقق النهائي
1. `GET https://<bridge>/api/health` → 200
2. من واجهة nova-platform افتح صفحة Agent Control → يجب أن تظهر الوكلاء الستة وحالة الجسر
3. أرسل مهمة اختبارية من الواجهة → يجب أن تعود `status: completed` من الجسر

ملاحظة: وضع Mailbox يتطلب عناوين الوكلاء الحقيقية من Agentverse — أنشئها مرة واحدة، ثم حدّث متغيرات `NOVA_*_ADDRESS` وأعد نشر worker.
