import math
import os
from statistics import mean
from datetime import datetime, timezone

from uagents import Agent, Context

from agents.procurement_protocol import (
    InventoryUpdateRequest,
    InventoryUpdateResponse,
    DemandForecastRequest,
    DemandForecastResponse,
)

AGENT_SEED = os.getenv("NOVA_INVENTORY_SEED")
if not AGENT_SEED:
    raise RuntimeError("Set NOVA_INVENTORY_SEED in the deployment environment.")

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

inventory_agent = Agent(
    name="nova_inventory_demand_forecasting",
    seed=AGENT_SEED,
    port=int(os.getenv("NOVA_INVENTORY_PORT", "8009")),
    mailbox=True,
)


@inventory_agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Inventory & Demand Forecasting Agent started")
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


@inventory_agent.on_message(model=DemandForecastRequest)
async def forecast_demand(ctx: Context, sender: str, msg: DemandForecastRequest):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected demand forecast request from an untrusted sender.")
        return

    try:
        history = msg.monthly_consumption
        if (
            not msg.request_id.strip()
            or not msg.material.strip()
            or not msg.unit.strip()
            or not history
            or len(history) > 60
            or not all(math.isfinite(value) and value >= 0 for value in history)
            or msg.lead_time_days < 0
            or not math.isfinite(msg.safety_stock)
            or not math.isfinite(msg.current_stock)
            or msg.safety_stock < 0
            or msg.current_stock < 0
        ):
            raise ValueError("Provide up to 60 months of non-negative consumption and valid stock/lead-time inputs.")

        average_monthly = mean(history)
        lead_time_demand = (average_monthly / 30.0) * msg.lead_time_days
        reorder_point = lead_time_demand + msg.safety_stock
        replenishment = max(0.0, reorder_point - msg.current_stock)
        ctx.storage.set(
            f"demand-history:{msg.material}",
            {"monthly_consumption": history, "updated_at": datetime.now(timezone.utc).isoformat(), "unit": msg.unit},
        )
        response = DemandForecastResponse(
            request_id=msg.request_id,
            material=msg.material,
            status="forecast_prepared",
            average_monthly_consumption=round(average_monthly, 3),
            estimated_lead_time_demand=round(lead_time_demand, 3),
            reorder_point=round(reorder_point, 3),
            suggested_replenishment=round(replenishment, 3),
            unit=msg.unit,
            explanation=(
                "Baseline forecast: arithmetic average of supplied monthly consumption, "
                "converted to daily demand using 30 days/month. Reorder point equals "
                "estimated lead-time demand plus supplied safety stock. This is a "
                "planning estimate, not an automatic purchase instruction."
            ),
        )
    except (ValueError, TypeError) as exc:
        response = DemandForecastResponse(
            request_id=msg.request_id or "invalid",
            material=msg.material,
            status="invalid_request",
            average_monthly_consumption=0.0,
            estimated_lead_time_demand=0.0,
            reorder_point=0.0,
            suggested_replenishment=0.0,
            unit=msg.unit,
            explanation=str(exc),
        )

    await ctx.send(sender, response)
    ctx.logger.info(f"Processed demand forecast {msg.request_id}: {response.status}")


if __name__ == "__main__":
    inventory_agent.run()
