import os

from uagents import Agent, Context

from agents.procurement_protocol import (
    DemandForecastRequest,
    DemandForecastResponse,
    FollowUpUpdateRequest,
    FollowUpUpdateResponse,
    InventoryUpdateRequest,
    InventoryUpdateResponse,
    NegotiationPlanRequest,
    NegotiationPlanResponse,
    PurchaseOrderDraftRequest,
    PurchaseOrderDraftResponse,
    QuotationAnalysisRequest,
    QuotationAnalysisResponse,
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
        QuotationAnalysisRequest(
            request_id="NOVA-QUOTE-SMOKE-TEST-001",
            quantity=10.0,
            quotations=[
                {
                    "supplier_name": "Test Supplier A",
                    "unit_price": 12.0,
                    "currency": "AED",
                    "delivery_days": 10,
                    "payment_terms": "30 days",
                    "quotation_reference": "TEST-Q-A",
                },
                {
                    "supplier_name": "Test Supplier B",
                    "unit_price": 11.0,
                    "currency": "AED",
                    "delivery_days": 14,
                    "payment_terms": "Advance payment",
                    "quotation_reference": "TEST-Q-B",
                },
            ],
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
        FollowUpUpdateRequest(
            request_id="NOVA-FOLLOWUP-SMOKE-TEST-001",
            po_reference="TEST-PO-001",
            supplier_name="Test Supplier",
            update_status="confirmed",
            promised_delivery_date="2099-12-31",
            actual_delivery_date="",
            tracking_reference="TEST-TRACKING",
            notes="Test only; no supplier contact.",
        ),
    )
    await ctx.send(
        MANAGER_ADDRESS,
        InventoryUpdateRequest(
            request_id="NOVA-INVENTORY-SMOKE-TEST-001",
            item_code="TEST-ITEM-001",
            material="Test inventory item",
            location="Test warehouse",
            on_hand=5.0,
            minimum_stock=10.0,
            reorder_quantity=20.0,
            unit="pcs",
        ),
    )
    await ctx.send(
        MANAGER_ADDRESS,
        DemandForecastRequest(
            request_id="NOVA-FORECAST-SMOKE-TEST-001",
            material="Test forecast item",
            monthly_consumption=[100.0, 110.0, 90.0],
            lead_time_days=30,
            safety_stock=20.0,
            current_stock=50.0,
            unit="pcs",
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


@smoke_test_client.on_message(model=QuotationAnalysisResponse)
async def receive_quotation_smoke_test_result(
    ctx: Context, sender: str, msg: QuotationAnalysisResponse
):
    ctx.logger.info(f"Quotation smoke test status: {msg.status}")
    ctx.logger.info(f"Ranked quotations returned: {len(msg.ranked_quotations)}")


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


@smoke_test_client.on_message(model=FollowUpUpdateResponse)
async def receive_follow_up_smoke_test_result(
    ctx: Context, sender: str, msg: FollowUpUpdateResponse
):
    ctx.logger.info(f"Follow-up smoke test status: {msg.status}")


@smoke_test_client.on_message(model=InventoryUpdateResponse)
async def receive_inventory_smoke_test_result(
    ctx: Context, sender: str, msg: InventoryUpdateResponse
):
    ctx.logger.info(f"Inventory smoke test status: {msg.status}")
    ctx.logger.info(f"Reorder required: {msg.reorder_required}")


@smoke_test_client.on_message(model=DemandForecastResponse)
async def receive_forecast_smoke_test_result(
    ctx: Context, sender: str, msg: DemandForecastResponse
):
    ctx.logger.info(f"Forecast smoke test status: {msg.status}")
    ctx.logger.info(f"Suggested replenishment: {msg.suggested_replenishment} {msg.unit}")


if __name__ == "__main__":
    smoke_test_client.run()
