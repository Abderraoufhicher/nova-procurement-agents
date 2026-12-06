import math
import os
from datetime import date, datetime, timezone

from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK

from agents.procurement_protocol import (
    PurchaseOrderDraftRequest,
    PurchaseOrderDraftResponse,
)

AGENT_SEED = os.getenv("NOVA_PURCHASE_ORDER_SEED")
if not AGENT_SEED:
    raise RuntimeError("Set NOVA_PURCHASE_ORDER_SEED in the deployment environment.")

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

purchase_order_agent = Agent(
    name="nova_purchase_order",
    seed=AGENT_SEED,
    port=int(os.getenv("NOVA_PURCHASE_ORDER_PORT", "8007")),
    mailbox=True,
    network=AGENT_NETWORK,
)


@purchase_order_agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Purchase Order Agent started")
    ctx.logger.info(f"Agent address: {purchase_order_agent.address}")
    ctx.logger.info(f"Manager route configured: {bool(MANAGER_ADDRESS)}")


@purchase_order_agent.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    ctx.logger.info(
        f"Purchase Order Agent heartbeat: {datetime.now(timezone.utc).isoformat()}"
    )


@purchase_order_agent.on_message(model=PurchaseOrderDraftRequest)
async def prepare_purchase_order_draft(
    ctx: Context, sender: str, msg: PurchaseOrderDraftRequest
):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected PO draft request from an untrusted sender.")
        return

    try:
        if (
            not msg.request_id.strip()
            or not msg.supplier_name.strip()
            or not msg.material.strip()
            or not msg.specification.strip()
            or not msg.unit.strip()
            or not msg.currency.strip()
            or not math.isfinite(msg.quantity)
            or not math.isfinite(msg.unit_price)
            or msg.quantity <= 0
            or msg.unit_price < 0
        ):
            raise ValueError("Supplier, material, specification, unit, currency, quantity and price are required and must be valid.")

        required_date = (
            date.fromisoformat(msg.required_delivery_date)
            if msg.required_delivery_date.strip()
            else None
        )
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

        response = PurchaseOrderDraftResponse(
            request_id=msg.request_id,
            status="draft_prepared_pending_approval",
            draft_reference=reference,
            draft_text=draft,
            total_value=total,
            currency=msg.currency.upper(),
            approval_required=True,
            release_allowed=False,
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
        response = PurchaseOrderDraftResponse(
            request_id=msg.request_id or "invalid",
            status="invalid_request",
            draft_reference="",
            draft_text=f"PO draft could not be prepared: {exc}",
            total_value=0.0,
            currency=msg.currency,
            approval_required=True,
            release_allowed=False,
            review_checks=[],
        )

    await ctx.send(sender, response)
    ctx.logger.info(f"Prepared PO draft {msg.request_id}: {response.status}")


if __name__ == "__main__":
    purchase_order_agent.run()
