"""Compact Arabic/French/English presentation for NOVA's six procurement roles."""
from __future__ import annotations


LABELS = {
    "ar": {
        "summary_quotes": "تم ترتيب العروض حسب إجمالي السعر ثم مدة التوريد. شروط الدفع للمراجعة.",
        "supplier": "المورد", "item": "الصنف", "spec": "المواصفات", "qty": "الكمية",
        "unit_price": "سعر الوحدة", "total": "الإجمالي", "delivery": "التوريد",
        "payment": "الدفع", "quoted": "السعر المعروض", "target": "السعر المستهدف",
        "negotiation": "مسودة تفاوض للمراجعة الداخلية فقط — غير مرسلة للمورد.",
        "review": "يرجى مراجعة السعر مع الحفاظ على المواصفات وموعد التوريد.",
        "po": "مسودة أمر شراء — بانتظار الموافقة البشرية، غير معتمد.",
        "location": "موقع التسليم", "date": "تاريخ التسليم", "terms": "شروط الدفع",
        "approval": "لا تُرسل أو تصدر هذه المسودة قبل اعتماد مسؤول مخوّل.",
        "followup": "متابعة أمر الشراء", "overdue": "تجاوز موعد التسليم المتفق عليه.",
        "escalate": "التواصل مع المورد وطلب موعد تسليم جديد مؤكد.",
        "monitor": "متابعة التحديثات وتسجيل أي تغيير من المورد.",
        "delivered": "التحقق من الكمية والحالة والمستندات قبل الإغلاق.",
        "cancelled": "تأكيد موافقة الإلغاء وتحديث سجل المشتريات.",
        "reorder": "وصل المخزون إلى حد إعادة الطلب؛ راجع الكمية المقترحة.",
        "stock_ok": "المخزون أعلى من الحد الأدنى.",
        "forecast": "تم احتساب الاستهلاك خلال مدة التوريد وإضافة مخزون الأمان. يلزم اعتماد بشري قبل إعادة الطلب.",
    },
    "fr": {
        "summary_quotes": "Offres classées par coût total, puis délai de livraison. Conditions de paiement à vérifier.",
        "supplier": "Fournisseur", "item": "Article", "spec": "Spécification", "qty": "Quantité",
        "unit_price": "Prix unitaire", "total": "Total", "delivery": "Livraison",
        "payment": "Paiement", "quoted": "Prix proposé", "target": "Prix cible",
        "negotiation": "Projet de négociation pour examen interne — non envoyé au fournisseur.",
        "review": "Réexaminer le prix sans modifier la spécification ni le délai requis.",
        "po": "Projet de bon de commande — en attente d'approbation humaine, non validé.",
        "location": "Lieu de livraison", "date": "Date requise", "terms": "Conditions de paiement",
        "approval": "Ne pas envoyer ni émettre avant validation par un approbateur autorisé.",
        "followup": "Suivi de commande", "overdue": "La date de livraison promise est dépassée.",
        "escalate": "Contacter le fournisseur et obtenir une nouvelle date confirmée.",
        "monitor": "Poursuivre le suivi et enregistrer les mises à jour du fournisseur.",
        "delivered": "Vérifier quantité, état et documents avant clôture.",
        "cancelled": "Confirmer l'autorisation d'annulation et mettre à jour le dossier.",
        "reorder": "Seuil de réapprovisionnement atteint ; vérifier la quantité proposée.",
        "stock_ok": "Le stock est supérieur au minimum.",
        "forecast": "La consommation pendant le délai fournisseur et le stock de sécurité ont été calculés. Validation humaine requise.",
    },
    "en": {
        "summary_quotes": "Ranked by comparable total price, then delivery time. Payment terms require review.",
        "supplier": "Supplier", "item": "Item", "spec": "Specification", "qty": "Quantity",
        "unit_price": "Unit price", "total": "Total", "delivery": "Delivery",
        "payment": "Payment", "quoted": "Quoted price", "target": "Target price",
        "negotiation": "Negotiation draft for internal review only — not sent to supplier.",
        "review": "Review the price while maintaining the required specification and delivery date.",
        "po": "Purchase order draft — pending human approval, not approved.",
        "location": "Delivery location", "date": "Required delivery date", "terms": "Payment terms",
        "approval": "Do not send or issue before approval by an authorized approver.",
        "followup": "Purchase order follow-up", "overdue": "The promised delivery date has passed.",
        "escalate": "Contact the supplier and obtain a newly confirmed delivery date.",
        "monitor": "Continue monitoring and record supplier updates.",
        "delivered": "Verify quantity, condition and documents before closing.",
        "cancelled": "Confirm cancellation authorization and update the procurement record.",
        "reorder": "Reorder threshold reached; review the suggested quantity.",
        "stock_ok": "Stock is above the minimum level.",
        "forecast": "Consumption over supplier lead time and safety stock were calculated. Human approval is required before replenishment.",
    },
}


def _money(value, currency):
    try:
        return f"{float(value):,.2f} {str(currency or '').upper()}".strip()
    except (TypeError, ValueError):
        return str(value or "—")


def localize_task_result(task: str, data: dict, result: dict, language: str) -> dict:
    """Return concise, localized report text while retaining the numeric evidence."""
    lang = language if language in LABELS else "en"
    t = LABELS[lang]
    out = dict(result)
    if task == "quotes":
        out["summary"] = t["summary_quotes"]
    elif task == "negotiation":
        supplier = data.get("supplier_name", "—")
        currency = data.get("currency", "")
        material = " ".join(x for x in (str(data.get("material", "")).strip(), str(data.get("specification", "")).strip()) if x)
        lines = [t["negotiation"], f"{t['supplier']}: {supplier}"]
        if material:
            lines.append(f"{t['item']}: {material}")
        lines.append(f"{t['quoted']}: {_money(data.get('current_unit_price'), currency)}")
        if float(data.get("target_unit_price") or 0) > 0:
            lines.append(f"{t['target']}: {_money(data.get('target_unit_price'), currency)}")
        lines.append(f"{t['qty']}: {data.get('quantity', '—')} {data.get('unit', '')} · {t['delivery']}: {data.get('delivery_days', '—')} days")
        lines.append(t["review"])
        out["draft_message"] = "\n".join(lines)
        out["review_notes"] = [t["approval"]]
    elif task == "po":
        currency = data.get("currency", "")
        total = float(data.get("quantity") or 0) * float(data.get("unit_price") or 0)
        lines = [
            t["po"], f"{t['supplier']}: {data.get('supplier_name', '—')}",
            f"{t['item']}: {data.get('material', '—')} · {t['spec']}: {data.get('specification', '—')}",
            f"{t['qty']}: {data.get('quantity', '—')} {data.get('unit', '')}",
            f"{t['unit_price']}: {_money(data.get('unit_price'), currency)} · {t['total']}: {_money(total, currency)}",
            f"{t['location']}: {data.get('delivery_location') or '—'} · {t['date']}: {data.get('required_delivery_date') or '—'}",
            f"{t['terms']}: {data.get('payment_terms') or '—'}", t["approval"],
        ]
        out["draft_text"] = "\n".join(lines)
        out["review_checks"] = [t["approval"]]
    elif task == "followup":
        status = str(data.get("update_status", "")).lower()
        overdue = bool(result.get("alert"))
        action = t["escalate"] if overdue else t["monitor"]
        if status == "delivered":
            action = t["delivered"]
        elif status == "cancelled":
            action = t["cancelled"]
        out["alert"] = t["overdue"] if overdue else ""
        out["summary"] = f"{t['followup']}: {data.get('po_reference', '—')} · {data.get('supplier_name', '—')} · {status}"
        out["next_action"] = action
    elif task == "inventory":
        out["alert"] = t["reorder"] if result.get("reorder_required") else t["stock_ok"]
    elif task == "forecast":
        out["explanation"] = t["forecast"]
    return out



def localize_rfq_team_result(result: dict, language: str) -> dict:
    """Localize the Procurement Manager's six-role RFQ status report."""
    lang = language if language in LABELS else "en"
    detail = {
        "ar": {
            "procurement_manager": "ينسق طلب عروض الأسعار ويوزع المهام حسب مرحلة العمل.",
            "quotation_analysis": "يبدأ عند تسجيل عروض الموردين.",
            "negotiation": "يعد توصيات التفاوض بعد تحليل العروض؛ دون أي التزام على المورد.",
            "purchase_orders": "يعد مسودة بعد اعتماد ترسية المورد من شخص مخوّل.",
            "supplier_follow_up": "يبدأ بعد إصدار أمر شراء معتمد.",
            "inventory_demand_forecasting": "يحتاج إلى بيانات المخزون وسجل الاستهلاك لإعداد التوقعات.",
        },
        "fr": {
            "procurement_manager": "Coordonne la demande de prix et répartit les tâches selon l'étape du processus.",
            "quotation_analysis": "Démarre lorsque les offres des fournisseurs sont enregistrées.",
            "negotiation": "Prépare des recommandations après l'analyse des offres, sans engagement fournisseur.",
            "purchase_orders": "Prépare un projet après validation humaine de l'attribution.",
            "supplier_follow_up": "Démarre après l'émission d'un bon de commande approuvé.",
            "inventory_demand_forecasting": "Nécessite les données de stock et l'historique de consommation.",
        },
        "en": {
            "procurement_manager": "Coordinates the RFQ and assigns work at each workflow stage.",
            "quotation_analysis": "Starts when supplier quotations are recorded.",
            "negotiation": "Prepares recommendations after quotation analysis; no supplier commitment.",
            "purchase_orders": "Prepares a draft only after a human approves the supplier award.",
            "supplier_follow_up": "Starts after an approved purchase order is issued.",
            "inventory_demand_forecasting": "Requires stock and consumption history before forecasting.",
        },
    }[lang]
    localized = dict(result)
    localized["agents"] = [
        {**agent, "detail": detail.get(agent.get("agent_key"), agent.get("detail", ""))}
        for agent in result.get("agents", [])
    ]
    return localized
