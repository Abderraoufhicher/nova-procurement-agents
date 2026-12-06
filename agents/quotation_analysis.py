import os
from datetime import datetime, timezone

from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK

from agents.procurement_protocol import (
    QuotationAnalysisRequest,
    QuotationAnalysisResponse,
    RankedQuotation,
)
from agents.procurement_rules import (
    ProcurementValidationError,
    compare_quotations,
)

AGENT_SEED = os.getenv("NOVA_QUOTATION_ANALYSIS_SEED")
if not AGENT_SEED:
    raise RuntimeError(
        "Set NOVA_QUOTATION_ANALYSIS_SEED in the deployment environment."
    )

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

quotation_analysis = Agent(
    name="nova_quotation_analysis",
    seed=AGENT_SEED,
    port=int(os.getenv("NOVA_QUOTATION_ANALYSIS_PORT", "8004")),
    mailbox=True,
    network=AGENT_NETWORK,
)


@quotation_analysis.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Quotation Analysis Agent started")
    ctx.logger.info(f"Agent address: {quotation_analysis.address}")
    ctx.logger.info(f"Manager route configured: {bool(MANAGER_ADDRESS)}")


@quotation_analysis.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    ctx.logger.info(
        f"Quotation Analysis heartbeat: {datetime.now(timezone.utc).isoformat()}"
    )


@quotation_analysis.on_message(model=QuotationAnalysisRequest)
async def analyze_quotations(
    ctx: Context, sender: str, msg: QuotationAnalysisRequest
):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected quotation request from an untrusted sender.")
        return

    try:
        if not msg.request_id.strip() or msg.quantity <= 0 or not msg.quotations:
            raise ProcurementValidationError(
                "Request ID, positive quantity and at least one quotation are required."
            )

        rows = []
        for quotation in msg.quotations:
            row = quotation.model_dump()
            row["quantity"] = msg.quantity
            rows.append(row)

        ranked = compare_quotations(rows)
        response = QuotationAnalysisResponse(
            request_id=msg.request_id,
            status="completed",
            summary=(
                "Quotations are ranked by comparable total price, then delivery time. "
                "Payment terms are displayed separately for human review; this is not "
                "an automatic award or purchase recommendation."
            ),
            ranked_quotations=[RankedQuotation(**row) for row in ranked],
        )
    except (ProcurementValidationError, TypeError, ValueError) as exc:
        response = QuotationAnalysisResponse(
            request_id=msg.request_id or "invalid",
            status="invalid_quotation_data",
            summary=str(exc),
            ranked_quotations=[],
        )

    await ctx.send(sender, response)
    ctx.logger.info(
        f"Processed quotation analysis {msg.request_id}: {response.status}"
    )


if __name__ == "__main__":
    quotation_analysis.run()
