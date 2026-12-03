"""End-to-end smoke test for NOVA Platform JWT auth and the six uAgents."""

from __future__ import annotations

import os
from uuid import uuid4

import requests
from dotenv import load_dotenv
from uagents import Agent, Context

from agents.procurement_protocol import (
    DemandForecastRequest, DemandForecastResponse,
    FollowUpUpdateRequest, FollowUpUpdateResponse,
    InventoryUpdateRequest, InventoryUpdateResponse,
    NegotiationPlanRequest, NegotiationPlanResponse,
    PurchaseOrderDraftRequest, PurchaseOrderDraftResponse,
    QuotationAnalysisRequest, QuotationAnalysisResponse,
)

load_dotenv()

NOVA_API_URL = os.getenv("NOVA_API_URL", "https://nova-api-xpv0.onrender.com").strip().rstrip("/")
NOVA_API_TOKEN = os.getenv("NOVA_API_TOKEN", "").strip()
CLIENT_SEED = os.getenv("NOVA_SMOKE_TEST_SEED")
MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()

if not CLIENT_SEED:
    raise RuntimeError("Set NOVA_SMOKE_TEST_SEED before running the smoke-test client.")
if not MANAGER_ADDRESS:
    raise RuntimeError("Set NOVA_PROCUREMENT_MANAGER_ADDRESS before running the smoke-test client.")


def verify_platform_connection() -> None:
    """Verify HTTPS, JWT authentication, company access and durable event ingestion."""
    if not NOVA_API_URL.startswith("https://"):
        raise RuntimeError("NOVA_API_URL must use HTTPS.")
    if len(NOVA_API_TOKEN.split(".")) != 3:
        raise RuntimeError("NOVA_API_TOKEN must be a valid JWT access token from NOVA Platform.")

    headers = {"Authorization": "Bearer " + NOVA_API_TOKEN}
    try:
        companies_response = requests.get(
            NOVA_API_URL + "/procurement/companies",
            headers=headers,
            timeout=(5, 15),
        )
        companies_response.raise_for_status()
        companies = companies_response.json()
        if not isinstance(companies, list) or not companies:
            raise RuntimeError("The JWT user has no active procurement company membership.")

        company_id = companies[0]["id"]
        event_key = "smoke-test:{}".format(uuid4().hex)
        event_response = requests.post(
            NOVA_API_URL + "/agents/events",
            headers=headers,
            json={
                "company_id": company_id,
                "event_key": event_key,
                "event_type": "agent_status",
                "request_id": "NOVA-AGENT-SMOKE-TEST",
                "rfq_id": None,
                "source_agent": "procurement_manager",
                "payload": {
                    "smoke_test": True,
                    "status": "platform_jwt_and_event_ingestion_connected",
                },
            },
            timeout=(5, 15),
        )
        event_response.raise_for_status()
    except requests.RequestException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status == 401:
            raise RuntimeError("NOVA_API_TOKEN was rejected or has expired. Sign in again and update the secret.") from exc
        if status == 403:
            raise RuntimeError("The JWT user lacks an active procurement role in the selected company.") from exc
        raise RuntimeError("Could not verify NOVA Platform API or persist the smoke-test event.") from exc

    print("NOVA Platform JWT authentication and /agents/events persistence: OK")
    print("Connected company ID: {}".format(company_id))


smoke_test_client = Agent(
    name="nova_procurement_smoke_test",
    seed=CLIENT_SEED,
    port=8003,
    mailbox=True,
)


@smoke_test_client.on_event("startup")
async def send_smoke_test(ctx: Context):
    ctx.logger.info("Testing the six-agent procurement team.")
    await ctx.send(MANAGER_ADDRESS, QuotationAnalysisRequest(
        request_id="NOVA-QUOTE-SMOKE-TEST-001", quantity=10.0,
        quotations=[
            {"supplier_name": "Test Supplier A", "unit_price": 12.0, "currency": "AED", "delivery_days": 10, "payment_terms": "30 days", "quotation_reference": "TEST-Q-A"},
            {"supplier_name": "Test Supplier B", "unit_price": 11.0, "currency": "AED", "delivery_days": 14, "payment_terms": "Advance payment", "quotation_reference": "TEST-Q-B"},
        ],
    ))
    await ctx.send(MANAGER_ADDRESS, NegotiationPlanRequest(
        request_id="NOVA-NEGOTIATION-SMOKE-TEST-001", supplier_name="Test Supplier",
        current_unit_price=100.0, target_unit_price=90.0, currency="AED",
        quantity=10.0, delivery_days=14, payment_terms="30 days",
        objectives=["Test negotiation draft only"], constraints=["Do not send to supplier"],
    ))
    await ctx.send(MANAGER_ADDRESS, PurchaseOrderDraftRequest(
        request_id="NOVA-PO-SMOKE-TEST-001", supplier_name="Test Supplier",
        supplier_address="Test address", quotation_reference="TEST-QUOTE-001",
        material="Test material", specification="Test specification", quantity=1.0,
        unit="lot", unit_price=100.0, currency="AED", delivery_location="Test location",
        required_delivery_date="2099-12-31", payment_terms="Test only", incoterm="DAP",
        notes="Test only; do not send.",
    ))
    await ctx.send(MANAGER_ADDRESS, FollowUpUpdateRequest(
        request_id="NOVA-FOLLOWUP-SMOKE-TEST-001", po_reference="TEST-PO-001",
        supplier_name="Test Supplier", update_status="confirmed",
        promised_delivery_date="2099-12-31", actual_delivery_date="",
        tracking_reference="TEST-TRACKING", notes="Test only; no supplier contact.",
    ))
    await ctx.send(MANAGER_ADDRESS, InventoryUpdateRequest(
        request_id="NOVA-INVENTORY-SMOKE-TEST-001", item_code="TEST-ITEM-001",
        material="Test inventory item", location="Test warehouse", on_hand=5.0,
        minimum_stock=10.0, reorder_quantity=20.0, unit="pcs",
    ))
    await ctx.send(MANAGER_ADDRESS, DemandForecastRequest(
        request_id="NOVA-FORECAST-SMOKE-TEST-001", material="Test forecast item",
        monthly_consumption=[100.0, 110.0, 90.0], lead_time_days=30,
        safety_stock=20.0, current_stock=50.0, unit="pcs",
    ))


@smoke_test_client.on_message(model=QuotationAnalysisResponse)
async def receive_quotation(ctx: Context, sender: str, msg: QuotationAnalysisResponse):
    ctx.logger.info("Quotation analysis {}: {}".format(msg.request_id, msg.status))


@smoke_test_client.on_message(model=NegotiationPlanResponse)
async def receive_negotiation(ctx: Context, sender: str, msg: NegotiationPlanResponse):
    ctx.logger.info("Negotiation {}: {}".format(msg.request_id, msg.status))


@smoke_test_client.on_message(model=PurchaseOrderDraftResponse)
async def receive_po(ctx: Context, sender: str, msg: PurchaseOrderDraftResponse):
    ctx.logger.info("PO draft {}: approval_required={}, release_allowed={}".format(msg.request_id, msg.approval_required, msg.release_allowed))


@smoke_test_client.on_message(model=FollowUpUpdateResponse)
async def receive_follow_up(ctx: Context, sender: str, msg: FollowUpUpdateResponse):
    ctx.logger.info("Follow-up {}: {}".format(msg.request_id, msg.status))


@smoke_test_client.on_message(model=InventoryUpdateResponse)
async def receive_inventory(ctx: Context, sender: str, msg: InventoryUpdateResponse):
    ctx.logger.info("Inventory {}: {}".format(msg.request_id, msg.status))


@smoke_test_client.on_message(model=DemandForecastResponse)
async def receive_forecast(ctx: Context, sender: str, msg: DemandForecastResponse):
    ctx.logger.info("Forecast {}: {}".format(msg.request_id, msg.status))


if __name__ == "__main__":
    verify_platform_connection()
    smoke_test_client.run()
