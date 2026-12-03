import os

from uagents import Agent, Context

from agents.procurement_protocol import (
    NegotiationPlanRequest,
    NegotiationPlanResponse,
    PurchaseOrderDraftRequest,
    PurchaseOrderDraftResponse,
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
        NegotiationPlanRequest(
            request_id="NOVA-NEGOTIATION-SMOKE-TEST-001",
            supplier_name="Test Supplier",
            current_unit_price=100.0,
            target_unit_price=90.0,
            currency="AED",
            quantity=10.0,
            delivery_days=14,
            payment_terms="30 days",
            objectives=["Test negotiation draft only"],
            constraints=["Do not send to supplier"],
        ),
    )
    await ctx.send(
        MANAGER_ADDRESS,
        PurchaseOrderDraftRequest(
            request_id="NOVA-PO-SMOKE-TEST-001",
            supplier_name="Test Supplier",
            supplier_address="Test address",
            quotation_reference="TEST-QUOTE-001",
            material="Test material",
            specification="Test specification",
            quantity=1.0,
            unit="lot",
            unit_price=100.0,
            currency="AED",
            delivery_location="Test location",
            required_delivery_date="2099-12-31",
            payment_terms="Test only",
            incoterm="DAP",
            notes="Test only; do not send.",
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


@smoke_test_client.on_message(model=RFQPreparationResponse)
async def receive_rfq_smoke_test_result(
    ctx: Context, sender: str, msg: RFQPreparationResponse
):
    ctx.logger.info(f"RFQ smoke test response from {sender}")
    ctx.logger.info(f"Request ID: {msg.request_id}")
    ctx.logger.info(f"Status: {msg.status}")
    ctx.logger.info(f"Draft subject: {msg.subject}")


@smoke_test_client.on_message(model=NegotiationPlanResponse)
async def receive_negotiation_smoke_test_result(
    ctx: Context, sender: str, msg: NegotiationPlanResponse
):
    ctx.logger.info(f"Negotiation smoke test response from {sender}")
    ctx.logger.info(f"Request ID: {msg.request_id}")
    ctx.logger.info(f"Status: {msg.status}")
    ctx.logger.info(f"Price gap: {msg.price_gap_percent}%")
    

@smoke_test_client.on_message(model=PurchaseOrderDraftResponse)
async def receive_po_smoke_test_result(
    ctx: Context, sender: str, msg: PurchaseOrderDraftResponse
):
    ctx.logger.info(f"PO smoke test response from {sender}")
    ctx.logger.info(f"Request ID: {msg.request_id}")
    ctx.logger.info(f"Status: {msg.status}")
    ctx.logger.info(f"Approval required: {msg.approval_required}")
    ctx.logger.info(f"Release allowed: {msg.release_allowed}")


if __name__ == "__main__":
    smoke_test_client.run()
