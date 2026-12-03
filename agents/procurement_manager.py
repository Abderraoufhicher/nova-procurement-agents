import os
from datetime import datetime, timezone

from uagents import Agent, Context

from agents.procurement_protocol import (
    SupplierResearchRequest,
    SupplierResearchResponse,
)

MANAGER_SEED = os.getenv("NOVA_PROCUREMENT_MANAGER_SEED")
if not MANAGER_SEED:
    raise RuntimeError(
        "Set NOVA_PROCUREMENT_MANAGER_SEED in the deployment environment."
    )

SUPPLIER_RESEARCH_ADDRESS = os.getenv("NOVA_SUPPLIER_RESEARCH_ADDRESS", "").strip()

procurement_manager = Agent(
    name="nova_procurement_manager",
    seed=MANAGER_SEED,
    port=int(os.getenv("NOVA_MANAGER_PORT", "8001")),
    mailbox=True,
)


@procurement_manager.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Procurement Manager Agent started")
    ctx.logger.info(f"Agent address: {procurement_manager.address}")
    if SUPPLIER_RESEARCH_ADDRESS:
        ctx.logger.info("Supplier Research route: configured")
    else:
        ctx.logger.warning(
            "Supplier Research route is not configured; requests will be rejected safely."
        )


@procurement_manager.on_interval(period=60.0)
async def system_status(ctx: Context):
    now = datetime.now(timezone.utc).isoformat()
    ctx.logger.info(f"Procurement Manager heartbeat: {now}")


@procurement_manager.on_message(model=SupplierResearchRequest)
async def route_supplier_research(
    ctx: Context, sender: str, msg: SupplierResearchRequest
):
    """Forward a validated request; never invent a supplier or a result."""
    if not SUPPLIER_RESEARCH_ADDRESS:
        await ctx.send(
            sender,
            SupplierResearchResponse(
                request_id=msg.request_id,
                status="route_not_configured",
                summary=(
                    "Supplier Research Agent address is not configured. "
                    "No supplier search was performed."
                ),
                suppliers=[],
            ),
        )
        return

    if not msg.request_id.strip() or not msg.material.strip() or msg.required_quantity <= 0:
        await ctx.send(
            sender,
            SupplierResearchResponse(
                request_id=msg.request_id or "invalid",
                status="invalid_request",
                summary="Request ID, material and a positive required quantity are mandatory.",
                suppliers=[],
            ),
        )
        return

    key = f"requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            SupplierResearchResponse(
                request_id=msg.request_id,
                status="duplicate_request_id",
                summary="This request ID is already being processed. Submit a unique request ID.",
                suppliers=[],
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(SUPPLIER_RESEARCH_ADDRESS, msg)
    ctx.logger.info(f"Forwarded supplier research request {msg.request_id}")


@procurement_manager.on_message(model=SupplierResearchResponse)
async def return_supplier_research(
    ctx: Context, sender: str, msg: SupplierResearchResponse
):
    """Return a research result to the original requester."""
    if not SUPPLIER_RESEARCH_ADDRESS or sender != SUPPLIER_RESEARCH_ADDRESS:
        ctx.logger.warning("Ignored SupplierResearchResponse from an untrusted sender.")
        return

    key = f"requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for request {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned supplier research response {msg.request_id}")


if __name__ == "__main__":
    procurement_manager.run()
