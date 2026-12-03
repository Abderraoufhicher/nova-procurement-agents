import math
import os
from datetime import datetime, timezone

from uagents import Agent, Context

from agents.procurement_protocol import (
    SupplierResearchRequest,
    SupplierResearchResponse,
)

RESEARCH_SEED = os.getenv("NOVA_SUPPLIER_RESEARCH_SEED")
if not RESEARCH_SEED:
    raise RuntimeError(
        "Set NOVA_SUPPLIER_RESEARCH_SEED in the deployment environment."
    )

supplier_research = Agent(
    name="nova_supplier_research",
    seed=RESEARCH_SEED,
    port=int(os.getenv("NOVA_SUPPLIER_RESEARCH_PORT", "8002")),
    mailbox=True,
)

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()


@supplier_research.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Supplier Research Agent started")
    ctx.logger.info("Responsibilities: supplier discovery, verification and comparison")
    ctx.logger.info(f"Agent address: {supplier_research.address}")
    if not MANAGER_ADDRESS:
        ctx.logger.warning(
            "Manager address is not configured; incoming requests will be rejected."
        )


@supplier_research.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    now = datetime.now(timezone.utc).isoformat()
    ctx.logger.info(f"Supplier Research Agent heartbeat: {now}")


@supplier_research.on_message(model=SupplierResearchRequest)
async def research_supplier_request(
    ctx: Context, sender: str, msg: SupplierResearchRequest
):
    """Accept only manager-routed requests; do not fabricate search results."""
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected supplier research request from an untrusted sender.")
        return

    if (
        not msg.request_id.strip()
        or not msg.material.strip()
        or not math.isfinite(msg.required_quantity)
        or msg.required_quantity <= 0
    ):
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

    ctx.logger.info(
        f"Received research request {msg.request_id} for {msg.material}"
    )

    # A live supplier-data provider has not yet been connected. Returning an
    # explicit status prevents empty or invented supplier records being treated
    # as completed research.
    await ctx.send(
        sender,
        SupplierResearchResponse(
            request_id=msg.request_id,
            status="research_provider_not_configured",
            summary=(
                "The request was received, but no live supplier-search provider "
                "is connected yet. No suppliers were invented or presented as verified."
            ),
            suppliers=[],
        ),
    )


if __name__ == "__main__":
    supplier_research.run()
