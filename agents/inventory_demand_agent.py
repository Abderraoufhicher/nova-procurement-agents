"""Single NOVA specialist for stock control and demand forecasting."""
import math
import os
from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK
from agents.procurement_protocol import (
    InventoryUpdateRequest, InventoryUpdateResponse,
    DemandForecastRequest, DemandForecastResponse,
)

SEED = os.getenv("NOVA_INVENTORY_DEMAND_SEED")
if not SEED:
    raise RuntimeError("Set NOVA_INVENTORY_DEMAND_SEED in the deployment environment.")

inventory_demand_agent = Agent(
    name="nova_inventory_demand_forecasting",
    seed=SEED,
    port=int(os.getenv("NOVA_INVENTORY_DEMAND_PORT", "8009")),
    mailbox=True,
    network=AGENT_NETWORK,
)


@inventory_demand_agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Inventory & Demand Forecasting Agent started")
    ctx.logger.info("Agent address: %s", inventory_demand_agent.address)


@inventory_demand_agent.on_message(model=InventoryUpdateRequest)
async def inventory_check(ctx: Context, sender: str, msg: InventoryUpdateRequest):
    values = (msg.on_hand, msg.minimum_stock, msg.reorder_quantity)
    if not msg.request_id.strip() or not msg.item_code.strip() or not all(math.isfinite(v) and v >= 0 for v in values):
        await ctx.send(sender, InventoryUpdateResponse(
            request_id=msg.request_id or "invalid", item_code=msg.item_code,
            status="invalid_request", on_hand=0.0, reorder_required=False,
            suggested_reorder_quantity=0.0, alert="Invalid inventory inputs.",
        ))
        return
    required = msg.on_hand <= msg.minimum_stock
    suggestion = max(msg.reorder_quantity, msg.minimum_stock - msg.on_hand) if required else 0.0
    await ctx.send(sender, InventoryUpdateResponse(
        request_id=msg.request_id, item_code=msg.item_code, status="completed",
        on_hand=msg.on_hand, reorder_required=required,
        suggested_reorder_quantity=suggestion,
        alert=("Reorder threshold reached; review replenishment." if required else "Stock is above the minimum level."),
    ))


@inventory_demand_agent.on_message(model=DemandForecastRequest)
async def demand_forecast(ctx: Context, sender: str, msg: DemandForecastRequest):
    history = msg.monthly_consumption
    if (
        not msg.request_id.strip() or not msg.material.strip() or not history
        or any(not math.isfinite(x) or x < 0 for x in history)
        or not math.isfinite(msg.current_stock) or msg.current_stock < 0
        or not math.isfinite(msg.safety_stock) or msg.safety_stock < 0
        or msg.lead_time_days < 0 or not msg.unit.strip()
    ):
        await ctx.send(sender, DemandForecastResponse(
            request_id=msg.request_id or "invalid", material=msg.material,
            status="invalid_request", average_monthly_consumption=0.0,
            estimated_lead_time_demand=0.0, reorder_point=0.0,
            suggested_replenishment=0.0, unit=msg.unit,
            explanation="Forecast inputs are missing or invalid.",
        ))
        return
    average = sum(history) / len(history)
    lead_demand = average * (msg.lead_time_days / 30.0)
    reorder_point = lead_demand + msg.safety_stock
    replenish = max(0.0, reorder_point - msg.current_stock)
    await ctx.send(sender, DemandForecastResponse(
        request_id=msg.request_id, material=msg.material, status="completed",
        average_monthly_consumption=round(average, 4),
        estimated_lead_time_demand=round(lead_demand, 4),
        reorder_point=round(reorder_point, 4),
        suggested_replenishment=round(replenish, 4), unit=msg.unit,
        explanation="Average historical monthly consumption was projected across supplier lead time, then safety stock was added. Human review is required before replenishment.",
    ))


if __name__ == "__main__":
    inventory_demand_agent.run()
