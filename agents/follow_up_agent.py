import os
from datetime import date, datetime, timezone

from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK

from agents.procurement_protocol import (
    FollowUpUpdateRequest,
    FollowUpUpdateResponse,
)

AGENT_SEED = os.getenv("NOVA_FOLLOW_UP_SEED")
if not AGENT_SEED:
    raise RuntimeError("Set NOVA_FOLLOW_UP_SEED in the deployment environment.")

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()
ALLOWED_STATUSES = {
    "pending",
    "ordered",
    "confirmed",
    "in_production",
    "dispatched",
    "delivered",
    "delayed",
    "cancelled",
}

follow_up_agent = Agent(
    name="nova_follow_up",
    seed=AGENT_SEED,
    port=int(os.getenv("NOVA_FOLLOW_UP_PORT", "8008")),
    mailbox=True,
    network=AGENT_NETWORK,
)


@follow_up_agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Follow-up Agent started")
    ctx.logger.info(f"Agent address: {follow_up_agent.address}")
    ctx.logger.info(f"Manager route configured: {bool(MANAGER_ADDRESS)}")


@follow_up_agent.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    ctx.logger.info(
        f"Follow-up Agent heartbeat: {datetime.now(timezone.utc).isoformat()}"
    )


@follow_up_agent.on_message(model=FollowUpUpdateRequest)
async def record_follow_up_update(
    ctx: Context, sender: str, msg: FollowUpUpdateRequest
):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected follow-up update from an untrusted sender.")
        return

    try:
        status = msg.update_status.strip().lower()
        if (
            not msg.request_id.strip()
            or not msg.po_reference.strip()
            or not msg.supplier_name.strip()
            or status not in ALLOWED_STATUSES
        ):
            raise ValueError("Request ID, PO reference, supplier and a supported status are required.")

        promised = (
            date.fromisoformat(msg.promised_delivery_date)
            if msg.promised_delivery_date.strip()
            else None
        )
        actual = (
            date.fromisoformat(msg.actual_delivery_date)
            if msg.actual_delivery_date.strip()
            else None
        )

        is_closed = status in {"delivered", "cancelled"}
        overdue = bool(promised and promised < date.today() and not is_closed)
        alert = "OVERDUE: promised delivery date has passed." if overdue else ""
        next_action = (
            "Escalate with supplier and obtain a revised committed date."
            if overdue
            else "Continue monitoring and update the record when the supplier provides new information."
        )
        if status == "delivered":
            next_action = "Verify delivery quantity, condition and supporting documents; close only after confirmation."
        elif status == "cancelled":
            next_action = "Confirm cancellation authorization and update the procurement record."

        record = {
            "po_reference": msg.po_reference,
            "supplier_name": msg.supplier_name,
            "status": status,
            "promised_delivery_date": promised.isoformat() if promised else "",
            "actual_delivery_date": actual.isoformat() if actual else "",
            "tracking_reference": msg.tracking_reference,
            "notes": msg.notes,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        ctx.storage.set(f"po-follow-up:{msg.po_reference}", record)

        response = FollowUpUpdateResponse(
            request_id=msg.request_id,
            po_reference=msg.po_reference,
            status=status,
            alert=alert,
            summary=(
                f"Follow-up record for {msg.po_reference} was updated. "
                f"Supplier: {msg.supplier_name}. Status: {status}."
            ),
            next_action=next_action,
        )
    except (ValueError, TypeError) as exc:
        response = FollowUpUpdateResponse(
            request_id=msg.request_id or "invalid",
            po_reference=msg.po_reference,
            status="invalid_request",
            alert="",
            summary=str(exc),
            next_action="Correct the update and resubmit.",
        )

    await ctx.send(sender, response)
    ctx.logger.info(f"Recorded follow-up update {msg.request_id}: {response.status}")


if __name__ == "__main__":
    follow_up_agent.run()
