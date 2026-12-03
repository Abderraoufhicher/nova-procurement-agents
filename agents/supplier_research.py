
from uagents import Agent, Context
from datetime import datetime, timezone

supplier_research = Agent(
    name="nova_supplier_research",
    seed="nova_supplier_research_seed_2026",
    port=8002,
    endpoint=["http://127.0.0.1:8002/submit"],
)


@supplier_research.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Supplier Research Agent started")
    ctx.logger.info("Responsibilities:")
    ctx.logger.info("- Supplier information")
    ctx.logger.info("- Supplier evaluation")
    ctx.logger.info("- Supplier comparison")


@supplier_research.on_interval(period=60.0)
async def heartbeat(ctx: Context):
    now = datetime.now(timezone.utc).isoformat()
    ctx.logger.info(f"Supplier Research Agent heartbeat: {now}")


if __name__ == "__main__":
    supplier_research.run()
