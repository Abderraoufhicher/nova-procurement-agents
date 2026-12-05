"""In-process implementations for NOVA's five specialist workflow roles.

These functions run under the existing Procurement Manager process when no
separate specialist Agentverse address is configured. They never send messages,
release purchase orders, award suppliers, or mutate NOVA business records.
"""
import math
from datetime import date, datetime, timezone

from agents.procurement_protocol import (
    DemandForecastRequest, DemandForecastResponse,
    FollowUpUpdateRequest, FollowUpUpdateResponse,
    InventoryUpdateRequest, InventoryUpdateResponse,
    NegotiationPlanRequest, NegotiationPlanResponse,
    PurchaseOrderDraftRequest, PurchaseOrderDraftResponse,
    QuotationAnalysisRequest, QuotationAnalysisResponse, RankedQuotation,
)
from agents.procurement_rules import ProcurementValidationError, compare_quotations


def run_local_specialist(message):
    """Dispatch a typed request to its matching NOVA specialist capability."""
    handlers = (
        (QuotationAnalysisRequest, analyze_quotations),
        (NegotiationPlanRequest, prepare_negotiation_plan),
        (PurchaseOrderDraftRequest, prepare_purchase_order_draft),
        (FollowUpUpdateRequest, prepare_follow_up_update),
        (InventoryUpdateRequest, check_inventory),
        (DemandForecastRequest, forecast_demand),
    )
    for model_type, handler in handlers:
        if isinstance(message, model_type):
            return handler(message)
    raise TypeError("Unsupported local specialist request type.")


def analyze_quotations(msg: QuotationAnalysisRequest) -> QuotationAnalysisResponse:
    try:
        if not msg.request_id.strip() or not math.isfinite(msg.quantity) or msg.quantity <= 0 or not msg.quotations:
            raise ProcurementValidationError("Request ID, positive quantity and at least one quotation are required.")
        rows = []
        for quotation in msg.quotations:
            row = quotation.model_dump()
            row["quantity"] = msg.quantity
            rows.append(row)
        ranked = compare_quotations(rows)
        return QuotationAnalysisResponse(
            request_id=msg.request_id, status="completed",
            summary=("Quotations are ranked by comparable total price, then delivery time. "
                     "Payment terms are displayed separately for human review; this is not "
                     "an automatic award or purchase recommendation."),
            ranked_quotations=[RankedQuotation(**row) for row in ranked],
        )
    except (ProcurementValidationError, TypeError, ValueError) as exc:
        return QuotationAnalysisResponse(
            request_id=msg.request_id or "invalid", status="invalid_quotation_data",
            summary=str(exc), ranked_quotations=[],
        )


def prepare_negotiation_plan(msg: NegotiationPlanRequest) -> NegotiationPlanResponse:
    try:
        values = (msg.current_unit_price, msg.target_unit_price, msg.quantity)
        if (not msg.request_id.strip() or not msg.supplier_name.strip() or not msg.currency.strip()
                or not all(math.isfinite(value) for value in values)
                or msg.current_unit_price <= 0 or msg.target_unit_price < 0
                or msg.quantity <= 0 or msg.delivery_days < 0):
            raise ValueError("Supplier, currency, positive quantity and valid prices/delivery are required.")
        gap = max(0.0, ((msg.current_unit_price - msg.target_unit_price) / msg.current_unit_price) * 100)
        has_target = msg.target_unit_price < msg.current_unit_price
        counteroffer = msg.target_unit_price if has_target else 0.0
        # Use only real history supplied by NOVA. Never manufacture a benchmark.
        history = []
        for record in msg.historical_prices:
            if (record.currency.strip().upper() != msg.currency.strip().upper()
                    or not math.isfinite(record.unit_price) or record.unit_price <= 0
                    or not math.isfinite(record.quantity) or record.quantity <= 0):
                continue
            if msg.material.strip() and record.material.strip().casefold() != msg.material.strip().casefold():
                continue
            if msg.specification.strip() and record.specification.strip().casefold() != msg.specification.strip().casefold():
                continue
            if msg.unit.strip() and record.unit.strip().casefold() != msg.unit.strip().casefold():
                continue
            history.append(record)
        history.sort(key=lambda record: record.date, reverse=True)
        history_lines = []
        if history:
            prices = [record.unit_price for record in history]
            average_price = sum(prices) / len(prices)
            median_price = sorted(prices)[len(prices) // 2] if len(prices) % 2 else (sorted(prices)[len(prices)//2 - 1] + sorted(prices)[len(prices)//2]) / 2
            history_lines = [
                f"Comparable historical records: {len(history)}",
                f"Historical average: {average_price:.2f} {msg.currency.upper()} per {msg.unit or 'unit'}",
                f"Historical median: {median_price:.2f} {msg.currency.upper()} per {msg.unit or 'unit'}",
                f"Historical range: {min(prices):.2f}–{max(prices):.2f} {msg.currency.upper()}",
                "Recent comparable records:",
            ]
            for record in history[:5]:
                history_lines.append(
                    f"- {record.date}: {record.unit_price:.2f} {record.currency.upper()} "
                    f"({record.supplier_name}; qty {record.quantity:g} {record.unit}; "
                    f"{record.source_type} {record.source_reference})"
                )
        else:
            history_lines = [
                "No comparable historical price records were supplied; no historical benchmark or target has been inferred."
            ]

        objectives = [item.strip() for item in msg.objectives if item.strip()]
        constraints = [item.strip() for item in msg.constraints if item.strip()]
        objective_text = "\n".join(f"- {item}" for item in objectives) or "- Seek improved commercial value without compromising specification or delivery."
        constraint_text = "\n".join(f"- {item}" for item in constraints) or "- Maintain the approved technical specification and required delivery schedule."
        if has_target:
            draft = f"""Dear {msg.supplier_name},

Thank you for your quotation. We would like to explore a commercial improvement for the following requirement.

Your quoted unit price: {msg.current_unit_price:.2f} {msg.currency.upper()}
Our requested target unit price: {msg.target_unit_price:.2f} {msg.currency.upper()}
Quantity: {msg.quantity:g}
Quoted delivery: {msg.delivery_days} days
Payment terms quoted: {msg.payment_terms or "Not stated"}

Could you please review your offer and confirm whether you can meet our target price while maintaining the quoted specification and delivery?

Our objectives:
{objective_text}

Our constraints:
{constraint_text}

This is a negotiation draft for internal review only and is not an acceptance, purchase order, or supplier commitment.

Best regards,
NOVA Procurement Team
"""
            status = "draft_prepared"
        else:
            draft = f"""Dear {msg.supplier_name},

Thank you for your quotation at {msg.current_unit_price:.2f} {msg.currency.upper()} per unit.

Please review your offer and advise whether any further price improvement, delivery benefit, or payment-term flexibility is available. Our current internal target is {msg.target_unit_price:.2f} {msg.currency.upper()} per unit, which is not below your quoted price.

This message is a draft for internal review only and is not an acceptance, purchase order, or supplier commitment.

Best regards,
NOVA Procurement Team
"""
            status = "target_not_below_current_price"
        draft += "\n\nHistorical price context (internal reference only):\n" + "\n".join(history_lines) + "\n"
        return NegotiationPlanResponse(
            request_id=msg.request_id, status=status, price_gap_percent=round(gap, 2),
            suggested_counteroffer=counteroffer, draft_message=draft,
            review_notes=history_lines + [
                "Confirm the target price is approved internally before sharing it.",
                "Compare total landed cost, not unit price alone.",
                "Check specification, quality documents, delivery date and quotation validity.",
                "Review payment terms, advance-payment exposure and credit period.",
                "Do not send this draft or make a commitment without human approval.",
            ],
        )
    except (ValueError, TypeError) as exc:
        return NegotiationPlanResponse(
            request_id=msg.request_id or "invalid", status="invalid_request",
            price_gap_percent=0.0, suggested_counteroffer=0.0,
            draft_message=f"Negotiation plan could not be prepared: {exc}", review_notes=[],
        )


def prepare_purchase_order_draft(msg: PurchaseOrderDraftRequest) -> PurchaseOrderDraftResponse:
    try:
        if (not msg.request_id.strip() or not msg.supplier_name.strip() or not msg.material.strip()
                or not msg.specification.strip() or not msg.unit.strip() or not msg.currency.strip()
                or not math.isfinite(msg.quantity) or not math.isfinite(msg.unit_price)
                or msg.quantity <= 0 or msg.unit_price < 0):
            raise ValueError("Supplier, material, specification, unit, currency, quantity and price are required and must be valid.")
        required_date = date.fromisoformat(msg.required_delivery_date) if msg.required_delivery_date.strip() else None
        total = round(msg.quantity * msg.unit_price, 2)
        reference = f"DRAFT-{msg.request_id}"
        draft = f"""PURCHASE ORDER - DRAFT ONLY
Draft Reference: {reference}
Status: PENDING HUMAN REVIEW - NOT RELEASED

SUPPLIER
{msg.supplier_name}
{msg.supplier_address}

REFERENCE
Quotation: {msg.quotation_reference or "Not provided"}

ITEM
Material: {msg.material}
Specification: {msg.specification}
Quantity: {msg.quantity:g} {msg.unit}
Unit Price: {msg.unit_price:.2f} {msg.currency.upper()}
Total Value: {total:.2f} {msg.currency.upper()}

DELIVERY
Delivery Location: {msg.delivery_location}
Required Delivery Date: {required_date.isoformat() if required_date else "To be confirmed"}
Incoterm: {msg.incoterm or "Not stated"}

COMMERCIAL TERMS
Payment Terms: {msg.payment_terms or "Not stated"}
Additional Notes: {msg.notes or "None"}

IMPORTANT
This is an internal draft only. It is not a purchase order, does not authorize
dispatch, and must not be sent to the supplier. A designated human approver
must review and approve it through the company's authorized process.
"""
        return PurchaseOrderDraftResponse(
            request_id=msg.request_id, status="draft_prepared_pending_approval",
            draft_reference=reference, draft_text=draft, total_value=total,
            currency=msg.currency.upper(), approval_required=True, release_allowed=False,
            review_checks=[
                "Verify supplier legal name, address and bank details independently.",
                "Match the material and specification against the approved RFQ and quotation.",
                "Confirm quantity, unit of measure, unit price and arithmetic.",
                "Confirm currency, taxes, freight, duties and total landed cost.",
                "Confirm delivery location, date, Incoterm and payment terms.",
                "Verify quotation validity and required certificates.",
                "Obtain recorded approval from an authorized human approver.",
                "Do not send or release this draft from this agent.",
            ],
        )
    except (ValueError, TypeError) as exc:
        return PurchaseOrderDraftResponse(
            request_id=msg.request_id or "invalid", status="invalid_request",
            draft_reference="", draft_text=f"PO draft could not be prepared: {exc}",
            total_value=0.0, currency=msg.currency, approval_required=True,
            release_allowed=False, review_checks=[],
        )


def prepare_follow_up_update(msg: FollowUpUpdateRequest) -> FollowUpUpdateResponse:
    allowed = {"pending", "ordered", "confirmed", "in_production", "dispatched", "delivered", "delayed", "cancelled"}
    try:
        status = msg.update_status.strip().lower()
        if not msg.request_id.strip() or not msg.po_reference.strip() or not msg.supplier_name.strip() or status not in allowed:
            raise ValueError("Request ID, PO reference, supplier and a supported status are required.")
        promised = date.fromisoformat(msg.promised_delivery_date) if msg.promised_delivery_date.strip() else None
        actual = date.fromisoformat(msg.actual_delivery_date) if msg.actual_delivery_date.strip() else None
        is_closed = status in {"delivered", "cancelled"}
        overdue = bool(promised and promised < date.today() and not is_closed)
        alert = "OVERDUE: promised delivery date has passed." if overdue else ""
        next_action = ("Escalate with supplier and obtain a revised committed date." if overdue
                       else "Continue monitoring and update the record when the supplier provides new information.")
        if status == "delivered":
            next_action = "Verify delivery quantity, condition and supporting documents; close only after confirmation."
        elif status == "cancelled":
            next_action = "Confirm cancellation authorization and update the procurement record."
        return FollowUpUpdateResponse(
            request_id=msg.request_id, po_reference=msg.po_reference, status=status, alert=alert,
            summary=f"Follow-up assessment for {msg.po_reference}. Supplier: {msg.supplier_name}. Status: {status}.",
            next_action=next_action,
        )
    except (ValueError, TypeError) as exc:
        return FollowUpUpdateResponse(
            request_id=msg.request_id or "invalid", po_reference=msg.po_reference,
            status="invalid_request", alert="", summary=str(exc),
            next_action="Correct the update and resubmit.",
        )


def check_inventory(msg: InventoryUpdateRequest) -> InventoryUpdateResponse:
    values = (msg.on_hand, msg.minimum_stock, msg.reorder_quantity)
    if not msg.request_id.strip() or not msg.item_code.strip() or not all(math.isfinite(v) and v >= 0 for v in values):
        return InventoryUpdateResponse(
            request_id=msg.request_id or "invalid", item_code=msg.item_code,
            status="invalid_request", on_hand=0.0, reorder_required=False,
            suggested_reorder_quantity=0.0, alert="Invalid inventory inputs.",
        )
    required = msg.on_hand <= msg.minimum_stock
    suggestion = max(msg.reorder_quantity, msg.minimum_stock - msg.on_hand) if required else 0.0
    return InventoryUpdateResponse(
        request_id=msg.request_id, item_code=msg.item_code, status="completed",
        on_hand=msg.on_hand, reorder_required=required, suggested_reorder_quantity=suggestion,
        alert=("Reorder threshold reached; review replenishment." if required else "Stock is above the minimum level."),
    )


def forecast_demand(msg: DemandForecastRequest) -> DemandForecastResponse:
    history = msg.monthly_consumption
    if (not msg.request_id.strip() or not msg.material.strip() or not history
            or any(not math.isfinite(x) or x < 0 for x in history)
            or not math.isfinite(msg.current_stock) or msg.current_stock < 0
            or not math.isfinite(msg.safety_stock) or msg.safety_stock < 0
            or msg.lead_time_days < 0 or not msg.unit.strip()):
        return DemandForecastResponse(
            request_id=msg.request_id or "invalid", material=msg.material,
            status="invalid_request", average_monthly_consumption=0.0,
            estimated_lead_time_demand=0.0, reorder_point=0.0,
            suggested_replenishment=0.0, unit=msg.unit,
            explanation="Forecast inputs are missing or invalid.",
        )
    average = sum(history) / len(history)
    lead_demand = average * (msg.lead_time_days / 30.0)
    reorder_point = lead_demand + msg.safety_stock
    replenish = max(0.0, reorder_point - msg.current_stock)
    return DemandForecastResponse(
        request_id=msg.request_id, material=msg.material, status="completed",
        average_monthly_consumption=round(average, 4),
        estimated_lead_time_demand=round(lead_demand, 4),
        reorder_point=round(reorder_point, 4),
        suggested_replenishment=round(replenish, 4), unit=msg.unit,
        explanation=("Average historical monthly consumption was projected across supplier lead time, "
                     "then safety stock was added. Human review is required before replenishment."),
    )
