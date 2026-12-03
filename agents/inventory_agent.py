import math
import os
from datetime import datetime, timezone

from uagents import Agent, Context

from agents.procurement_protocol import (
    InventoryUpdateRequest,
    InventoryUpdateResponse,
)

AGENT_SEED = os.getenv("NOVA_INVENTORY_SEED")
if not AGENT_SEED:
    raise RuntimeError("Set NOVA_INVENTORY_SEED in the deployment environment.")

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

inventory_agent = Agent(
    name="nova_inventory_management",
    seed=AGENT_SEED,
    port=int(os.getenv("NOVA_INVENTORY_PORT", "8009")),
    mailbox=True,
)


@inventory_agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Inventory Management Agent started")
    ctx.logger.info(f"Agent address: {inventory_agent.address}")
    ctx.logger.info(f"Manager route configured: {bool(MANAGER_ADDRESS)}")


@inventory_agent.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    ctx.logger.info(
        f"Inventory Agent heartbeat: {datetime.now(timezone.utc).isoformat()}"
    )


@inventory_agent.on_message(model=InventoryUpdateRequest)
async def update_inventory(ctx: Context, sender: str, msg: InventoryUpdateRequest):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected inventory update from an untrusted sender.")
        return

    try:
        values = (msg.on_hand, msg.minimum_stock, msg.reorder_quantity)
        if (
            not msg.request_id.strip()
            or not msg.item_code.strip()
            or not msg.material.strip()
            or not msg.unit.strip()
            or not all(math.isfinite(value) for value in values)
            or msg.on_hand < 0
            or msg.minimum_stock < 0
            or msg.reorder_quantity <= 0
        ):
            raise ValueError("Item, unit and valid non-negative stock levels are required.")

        reorder_required = msg.on_hand <= msg.minimum_stock
        suggested = (
            max(msg.reorder_quantity, msg.minimum_stock - msg.on_hand)
            if reorder_required
            else 0.0
        )
        alert = (
            f"REORDER REVIEW REQUIRED: {msg.item_code} is at or below minimum stock."
            if reorder_required
            else "Stock is above the minimum threshold."
        )

        record = {
            "item_code": msg.item_code,
            "material": msg.material,
            "location": msg.location,
            "on_hand": msg.on_hand,
            "minimum_stock": msg.minimum_stock,
            "reorder_quantity": msg.reorder_quantity,
            "unit": msg.unit,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        ctx.storage.set(f"inventory:{msg.item_code}:{msg.location}", record)

        response = InventoryUpdateResponse(
            request_id=msg.request_id,
            item_code=msg.item_code,
            status="reorder_review_required" if reorder_required else "stock_updated",
            on_hand=msg.on_hand,
            reorder_required=reorder_required,
            suggested_reorder_quantity=suggested,
            alert=alert,
        )
    except (ValueError, TypeError) as exc:
        response = InventoryUpdateResponse(
            request_id=msg.request_id or "invalid",
            item_code=msg.item_code,
            status="invalid_request",
            on_hand=msg.on_hand,
            reorder_required=False,
            suggested_reorder_quantity=0.0,
            alert=str(exc),
        )

    await ctx.send(sender, response)
    ctx.logger.info(f"Processed inventory update {msg.request_id}: {response.status}")


if __name__ == "__main__":
    inventory_agent.run()
