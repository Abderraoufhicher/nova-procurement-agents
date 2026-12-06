import math
import os
from datetime import datetime, timezone

from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK

from agents.procurement_protocol import (
    NegotiationPlanRequest,
    NegotiationPlanResponse,
)

AGENT_SEED = os.getenv("NOVA_NEGOTIATION_AGENT_SEED")
if not AGENT_SEED:
    raise RuntimeError("Set NOVA_NEGOTIATION_AGENT_SEED in the deployment environment.")

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

negotiation_agent = Agent(
    name="nova_negotiation_agent",
    seed=AGENT_SEED,
    port=int(os.getenv("NOVA_NEGOTIATION_AGENT_PORT", "8006")),
    mailbox=True,
    network=AGENT_NETWORK,
)


@negotiation_agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Negotiation Agent started")
    ctx.logger.info(f"Agent address: {negotiation_agent.address}")
    ctx.logger.info(f"Manager route configured: {bool(MANAGER_ADDRESS)}")


@negotiation_agent.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    ctx.logger.info(
        f"Negotiation Agent heartbeat: {datetime.now(timezone.utc).isoformat()}"
    )


@negotiation_agent.on_message(model=NegotiationPlanRequest)
async def prepare_negotiation_plan(
    ctx: Context, sender: str, msg: NegotiationPlanRequest
):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected negotiation request from an untrusted sender.")
        return

    try:
        values = (
            msg.current_unit_price,
            msg.target_unit_price,
            msg.quantity,
        )
        if (
            not msg.request_id.strip()
            or not msg.supplier_name.strip()
            or not msg.currency.strip()
            or not all(math.isfinite(value) for value in values)
            or msg.current_unit_price <= 0
            or msg.target_unit_price < 0
            or msg.quantity <= 0
            or msg.delivery_days < 0
        ):
            raise ValueError("Supplier, currency, positive quantity and valid prices/delivery are required.")

        gap = max(
            0.0,
            ((msg.current_unit_price - msg.target_unit_price) / msg.current_unit_price) * 100,
        )
        has_target = msg.target_unit_price < msg.current_unit_price
        counteroffer = msg.target_unit_price if has_target else 0.0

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

        response = NegotiationPlanResponse(
            request_id=msg.request_id,
            status=status,
            price_gap_percent=round(gap, 2),
            suggested_counteroffer=counteroffer,
            draft_message=draft,
            review_notes=[
                "Confirm the target price is approved internally before sharing it.",
                "Compare total landed cost, not unit price alone.",
                "Check specification, quality documents, delivery date and quotation validity.",
                "Review payment terms, advance-payment exposure and credit period.",
                "Do not send this draft or make a commitment without human approval.",
            ],
        )
    except (ValueError, TypeError) as exc:
        response = NegotiationPlanResponse(
            request_id=msg.request_id or "invalid",
            status="invalid_request",
            price_gap_percent=0.0,
            suggested_counteroffer=0.0,
            draft_message=f"Negotiation plan could not be prepared: {exc}",
            review_notes=[],
        )

    await ctx.send(sender, response)
    ctx.logger.info(f"Prepared negotiation plan {msg.request_id}: {response.status}")


if __name__ == "__main__":
    negotiation_agent.run()
