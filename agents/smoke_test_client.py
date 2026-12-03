import os

from uagents import Agent, Context

from agents.procurement_protocol import (
    SupplierResearchRequest,
    RFQPreparationRequest,
    RFQPreparationResponse,
    SupplierResearchResponse,
)

CLIENT_SEED = os.getenv("NOVA_SMOKE_TEST_SEED")
MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

if not CLIENT_SEED:
    raise RuntimeError("Set NOVA_SMOKE_TEST_SEED before running the smoke-test client.")
if not MANAGER_ADDRESS:
    raise RuntimeError("Set NOVA_PROCUREMENT_MANAGER_ADDRESS before running the smoke-test client.")

smoke_test_client = Agent(
    name="nova_procurement_smoke_test",
    seed=CLIENT_SEED,
    port=8003,
    mailbox=True,
)


@smoke_test_client.on_event("startup")
async def send_smoke_test(ctx: Context):
    ctx.logger.info("Sending NOVA agent-to-agent connectivity test.")
    await ctx.send(
        MANAGER_ADDRESS,
        SupplierResearchRequest(
            request_id="NOVA-SMOKE-TEST-001",
            material="Connectivity test material",
            specification="Test request only; do not contact suppliers.",
            delivery_location="Test location",
            required_quantity=1.0,
        ),
    )
    await ctx.send(
        MANAGER_ADDRESS,
        RFQPreparationRequest(
            request_id="NOVA-RFQ-SMOKE-TEST-001",
            material="Connectivity test material",
            specification="Test specification; not for commercial use.",
            quantity=1.0,
            unit="lot",
            delivery_location="Test location",
            required_delivery_date="",
            response_deadline="2099-12-31",
            payment_terms="Test only",
            requested_documents=["Test certificate"],
        ),
    )


@smoke_test_client.on_message(model=SupplierResearchResponse)
async def receive_smoke_test_result(
    ctx: Context, sender: str, msg: SupplierResearchResponse
):
    ctx.logger.info(f"Smoke test response from {sender}")
    ctx.logger.info(f"Request ID: {msg.request_id}")
    ctx.logger.info(f"Status: {msg.status}")
    ctx.logger.info(f"Summary: {msg.summary}")
    ctx.logger.info(f"Supplier records returned: {len(msg.suppliers)}")


if __name__ == "__main__":
    smoke_test_client.run()


@smoke_test_client.on_message(model=RFQPreparationResponse)
async def receive_rfq_smoke_test_result(
    ctx: Context, sender: str, msg: RFQPreparationResponse
):
    ctx.logger.info(f"RFQ smoke test response from {sender}")
    ctx.logger.info(f"Request ID: {msg.request_id}")
    ctx.logger.info(f"Status: {msg.status}")
    ctx.logger.info(f"Draft subject: {msg.subject}")
