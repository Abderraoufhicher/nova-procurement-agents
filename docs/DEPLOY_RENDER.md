# نشر فريق الوكلاء الستة + الجسر على Render (دليل نشر فعلي)

## ماذا سينشر هذا الملف؟
`render.yaml` في جذر المستودع ينشر خدمتين:

1. **nova-agents-bridge** (web service): `uvicorn agents.api_bridge:app --host 0.0.0.0 --port $PORT` — هذه هي القناة التي يستدعيها `app/procurement/agent_control.py` في منصة NOVA عبر `POST /api/tasks/{task}` و`POST /api/rfq-team/start` مع `Authorization: Bearer <PROCUREMENT_AGENT_GATEWAY_TOKEN>`.
2. **nova-agents-team** (worker): يشغّل `python agents/run_procurement_team.py` — الوكلاء الستة في وضع Agentverse Mailbox.

## خطوات النشر (من لوحة Render — تتطلب صلاحية مالك الحساب)
1. Render → **New → Blueprint** → اختر المستودع `AbderraoufHicher/nova-procurement-agents`.
2. راجع خطة كل خدمة قبل Apply. ملف Blueprint الحالي يطلب خطة `starter` للخدمتين؛ لا تضغط Apply إذا لم توافق على التكلفة.
3. أضف القيم الحقيقية لكل متغير `sync: false` في Render Environment. لا تضعها في GitHub أو المحادثة:
   - `NOVA_API_TOKEN`: JWT صالح لمستخدم عضو فعّال في شركة على منصة NOVA.
   - `NOVA_BRIDGE_API_TOKEN`: سر عشوائي لا يقل عن 32 حرفاً؛ القيمة نفسها تُستخدم في `PROCUREMENT_AGENT_GATEWAY_TOKEN` داخل خدمة `nova-api`.
   - البذور الستة الفريدة: `NOVA_PROCUREMENT_MANAGER_SEED`, `NOVA_QUOTATION_ANALYSIS_SEED`, `NOVA_NEGOTIATION_AGENT_SEED`, `NOVA_PURCHASE_ORDER_SEED`, `NOVA_FOLLOW_UP_SEED`, `NOVA_INVENTORY_DEMAND_SEED`.
   - عناوين Agentverse الستة المقابلة: `NOVA_PROCUREMENT_MANAGER_ADDRESS`, `NOVA_QUOTATION_ANALYSIS_ADDRESS`, `NOVA_NEGOTIATION_AGENT_ADDRESS`, `NOVA_PURCHASE_ORDER_ADDRESS`, `NOVA_FOLLOW_UP_AGENT_ADDRESS`, `NOVA_INVENTORY_DEMAND_AGENT_ADDRESS`.
   - أسرار الحسابات: `NOVA_ACCOUNTS_SESSION_SECRET` (32+ حرفاً)، `NOVA_ACCOUNTS_BOOTSTRAP_KEY` (24+ حرفاً)، و`NOVA_BACKUP_ENCRYPTION_KEY` وفق متطلبات وحدة الحسابات.
   - `NOVA_SMOKE_TEST_SEED` قيمة اختبار خاصة غير معاد استخدامها.
4. لاحظ أن مشغل worker يشغّل `scripts/check_env.py`، لذلك يجب أيضاً إضافة `NOVA_BRIDGE_API_TOKEN`, `NOVA_ACCOUNTS_SESSION_SECRET`, و`NOVA_ACCOUNTS_BOOTSTRAP_KEY` إلى worker، كما هو معرف في Blueprint.
5. اضغط Apply بعد مراجعة التكلفة وإكمال المتغيرات.

## الربط من جهة منصة NOVA
في خدمة `nova-api` → Environment:
```
PROCUREMENT_AGENT_GATEWAY_URL=https://<رابط nova-agents-bridge>
PROCUREMENT_AGENT_GATEWAY_TOKEN=<نفس قيمة NOVA_BRIDGE_API_TOKEN>
```
ثم انشر خدمة `nova-api`.

## التحقق النهائي
1. `GET https://<bridge>/health` → 200. المسار الصحيح في `agents/api_bridge.py` هو `/health`.
2. اختبر اتصال المنصة بالجسر.
3. أرسل مهمة اختبارية آمنة لكل وكيل وتأكد من وصول الرد وحفظ الحدث.
4. لا تعتبر نجاح Health Check أو CI وحده دليلاً على اتصال الوكلاء الستة.
