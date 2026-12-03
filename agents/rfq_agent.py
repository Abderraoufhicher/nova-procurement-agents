import math
import os
from datetime import date, datetime, timezone

from uagents import Agent, Context

from agents.procurement_protocol import (
    RFQPreparationRequest,
    RFQPreparationResponse,
)

AGENT_SEED = os.getenv("NOVA_RFQ_AGENT_SEED")
if not AGENT_SEED:
    raise RuntimeError("Set NOVA_RFQ_AGENT_SEED in the deployment environment.")

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

rfq_agent = Agent(
    name="nova_rfq_agent",
    seed=AGENT_SEED,
    port=int(os.getenv("NOVA_RFQ_AGENT_PORT", "8005")),
    mailbox=True,
)


@rfq_agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA RFQ Agent started")
    ctx.logger.info(f"Agent address: {rfq_agent.address}")
    ctx.logger.info(f"Manager route configured: {bool(MANAGER_ADDRESS)}")


@rfq_agent.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    ctx.logger.info(f"RFQ Agent heartbeat: {datetime.now(timezone.utc).isoformat()}")


@rfq_agent.on_message(model=RFQPreparationRequest)
async def prepare_rfq(ctx: Context, sender: str, msg: RFQPreparationRequest):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected RFQ request from an untrusted sender.")
        return

    try:
        if (
            not msg.request_id.strip()
            or not msg.material.strip()
            or not msg.specification.strip()
            or not math.isfinite(msg.quantity)
            or msg.quantity <= 0
            or not msg.unit.strip()
            or not msg.delivery_location.strip()
            or not msg.response_deadline.strip()
        ):
            raise ValueError("Request ID, material, specification, quantity, unit, location and response deadline are required.")

        response_deadline = date.fromisoformat(msg.response_deadline)
        required_date = (
            date.fromisoformat(msg.required_delivery_date)
            if msg.required_delivery_date.strip()
            else None
        )
        if response_deadline < date.today():
            raise ValueError("Quotation response deadline cannot be in the past.")
        if required_date and required_date < date.today():
            raise ValueError("Required delivery date cannot be in the past.")

        subject = f"Request for Quotation - {msg.material}"
        documents = [item.strip() for item in msg.requested_documents if item.strip()]
        document_text = "\n".join(f"- {item}" for item in documents) or "- Please advise which technical and compliance documents are available."

        draft = f"""Dear Sales Team,

Please provide your formal quotation for the following requirement.

Material: {msg.material}
Specification / Standard: {msg.specification}
Required Quantity: {msg.quantity:g} {msg.unit}
Delivery Location: {msg.delivery_location}
Required Delivery Date: {required_date.isoformat() if required_date else "To be confirmed"}
Quotation Submission Deadline: {response_deadline.isoformat()}
Payment Terms Requested: {msg.payment_terms.strip() or "Please state your available payment terms"}

Please include the following with your quotation:
{document_text}

Kindly confirm material availability, country of origin, applicable certificates, delivery lead time, quotation validity, payment terms, and any exclusions.

This RFQ is for quotation and evaluation purposes only. It is not a purchase order or commitment to buy.

Best regards,
NOVA Procurement Team
"""

        response = RFQPreparationResponse(
            request_id=msg.request_id,
            status="draft_prepared",
            subject=subject,
            draft_body=draft,
            checklist=[
                "Confirm specification and applicable standard.",
                "Confirm quantity and unit of measure.",
                "Confirm required delivery location and date.",
                "Confirm quotation deadline and validity.",
                "Request country of origin and material certificates where applicable.",
                "Compare delivery, payment terms, exclusions and total landed cost.",
                "Obtain human approval before sending or making any commitment.",
            ],
        )
    except (ValueError, TypeError) as exc:
        response = RFQPreparationResponse(
            request_id=msg.request_id or "invalid",
            status="invalid_request",
            subject="",
            draft_body=f"RFQ could not be prepared: {exc}",
            checklist=[],
        )

    await ctx.send(sender, response)
    ctx.logger.info(f"Prepared RFQ {msg.request_id}: {response.status}")


if __name__ == "__main__":
    rfq_agent.run()
