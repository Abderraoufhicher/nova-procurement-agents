
from uagents import Agent, Context
from datetime import datetime, timezone

procurement_manager = Agent(
    name="nova_procurement_manager",
    seed="nova_procurement_manager_seed_2026",
    port=8001,
    endpoint=["http://127.0.0.1:8001/submit"],
)

@procurement_manager.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Procurement Manager Agent started")
    ctx.logger.info("System: NOVA Procurement AI")
    ctx.logger.info("Status: Active")

@procurement_manager.on_interval(period=60.0)
async def system_status(ctx: Context):
    now = datetime.now(timezone.utc).isoformat()
    ctx.logger.info(f"Procurement Manager heartbeat: {now}")

if __name__ == "__main__":
    procurement_manager.run()
