import math
import os
from datetime import datetime, timezone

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
    RFQPreparationRequest,
    RFQPreparationResponse,
    RFQTeamStartRequest,
    RFQTeamStartResponse,
    RFQTeamAgentStatus,
    SupplierResearchRequest,
    SupplierResearchResponse,
)

MANAGER_SEED = os.getenv("NOVA_PROCUREMENT_MANAGER_SEED")
if not MANAGER_SEED:
    raise RuntimeError(
        "Set NOVA_PROCUREMENT_MANAGER_SEED in the deployment environment."
    )

SUPPLIER_RESEARCH_ADDRESS = os.getenv("NOVA_SUPPLIER_RESEARCH_ADDRESS", "").strip()
QUOTATION_ANALYSIS_ADDRESS = os.getenv("NOVA_QUOTATION_ANALYSIS_ADDRESS", "").strip()
RFQ_AGENT_ADDRESS = os.getenv("NOVA_RFQ_AGENT_ADDRESS", "").strip()
NEGOTIATION_AGENT_ADDRESS = os.getenv("NOVA_NEGOTIATION_AGENT_ADDRESS", "").strip()
PURCHASE_ORDER_AGENT_ADDRESS = os.getenv("NOVA_PURCHASE_ORDER_AGENT_ADDRESS", "").strip()
FOLLOW_UP_AGENT_ADDRESS = os.getenv("NOVA_FOLLOW_UP_AGENT_ADDRESS", "").strip()
INVENTORY_AGENT_ADDRESS = os.getenv("NOVA_INVENTORY_AGENT_ADDRESS", "").strip()
DEMAND_FORECAST_AGENT_ADDRESS = os.getenv("NOVA_DEMAND_FORECAST_AGENT_ADDRESS", "").strip()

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
    ctx.logger.info(
        f"Supplier Research route configured: {bool(SUPPLIER_RESEARCH_ADDRESS)}"
    )
    ctx.logger.info(
        f"Quotation Analysis route configured: {bool(QUOTATION_ANALYSIS_ADDRESS)}"
    )
    ctx.logger.info(f"RFQ route configured: {bool(RFQ_AGENT_ADDRESS)}")
    ctx.logger.info(f"Negotiation route configured: {bool(NEGOTIATION_AGENT_ADDRESS)}")
    ctx.logger.info(f"Purchase Order route configured: {bool(PURCHASE_ORDER_AGENT_ADDRESS)}")
    ctx.logger.info(f"Follow-up route configured: {bool(FOLLOW_UP_AGENT_ADDRESS)}")
    ctx.logger.info(f"Inventory route configured: {bool(INVENTORY_AGENT_ADDRESS)}")
    ctx.logger.info(f"Demand Forecast route configured: {bool(DEMAND_FORECAST_AGENT_ADDRESS)}")


@procurement_manager.on_interval(period=60.0)
async def system_status(ctx: Context):
    now = datetime.now(timezone.utc).isoformat()
    ctx.logger.info(f"Procurement Manager heartbeat: {now}")


@procurement_manager.on_message(model=SupplierResearchRequest)
async def route_supplier_research(
    ctx: Context, sender: str, msg: SupplierResearchRequest
):
    if not SUPPLIER_RESEARCH_ADDRESS:
        await ctx.send(
            sender,
            SupplierResearchResponse(
                request_id=msg.request_id,
                status="route_not_configured",
                summary="Supplier Research Agent address is not configured. No search was performed.",
                suppliers=[],
            ),
        )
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


@procurement_manager.on_message(model=InventoryUpdateRequest)
async def route_inventory_update(
    ctx: Context, sender: str, msg: InventoryUpdateRequest
):
    if not INVENTORY_AGENT_ADDRESS:
        await ctx.send(
            sender,
            InventoryUpdateResponse(
                request_id=msg.request_id,
                item_code=msg.item_code,
                status="route_not_configured",
                on_hand=msg.on_hand,
                reorder_required=False,
                suggested_reorder_quantity=0.0,
                alert="Inventory Agent address is not configured.",
            ),
        )
        return

    if not msg.request_id.strip() or not msg.item_code.strip() or not msg.material.strip():
        await ctx.send(
            sender,
            InventoryUpdateResponse(
                request_id=msg.request_id or "invalid",
                item_code=msg.item_code,
                status="invalid_request",
                on_hand=msg.on_hand,
                reorder_required=False,
                suggested_reorder_quantity=0.0,
                alert="Request ID, item code and material are required.",
            ),
        )
        return

    key = f"inventory_requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            InventoryUpdateResponse(
                request_id=msg.request_id,
                item_code=msg.item_code,
                status="duplicate_request_id",
                on_hand=msg.on_hand,
                reorder_required=False,
                suggested_reorder_quantity=0.0,
                alert="This inventory update ID is already being processed.",
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(INVENTORY_AGENT_ADDRESS, msg)
    ctx.logger.info(f"Forwarded inventory update {msg.request_id}")


@procurement_manager.on_message(model=InventoryUpdateResponse)
async def return_inventory_update(
    ctx: Context, sender: str, msg: InventoryUpdateResponse
):
    if not INVENTORY_AGENT_ADDRESS or sender != INVENTORY_AGENT_ADDRESS:
        ctx.logger.warning("Ignored inventory response from an untrusted sender.")
        return

    key = f"inventory_requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for inventory update {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned inventory update {msg.request_id}")


@procurement_manager.on_message(model=DemandForecastRequest)
async def route_demand_forecast(
    ctx: Context, sender: str, msg: DemandForecastRequest
):
    if not DEMAND_FORECAST_AGENT_ADDRESS:
        await ctx.send(
            sender,
            DemandForecastResponse(
                request_id=msg.request_id,
                material=msg.material,
                status="route_not_configured",
                average_monthly_consumption=0.0,
                estimated_lead_time_demand=0.0,
                reorder_point=0.0,
                suggested_replenishment=0.0,
                unit=msg.unit,
                explanation="Demand Forecast Agent address is not configured.",
            ),
        )
        return

    if not msg.request_id.strip() or not msg.material.strip() or not msg.monthly_consumption:
        await ctx.send(
            sender,
            DemandForecastResponse(
                request_id=msg.request_id or "invalid",
                material=msg.material,
                status="invalid_request",
                average_monthly_consumption=0.0,
                estimated_lead_time_demand=0.0,
                reorder_point=0.0,
                suggested_replenishment=0.0,
                unit=msg.unit,
                explanation="Request ID, material and monthly consumption history are required.",
            ),
        )
        return

    key = f"demand_requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            DemandForecastResponse(
                request_id=msg.request_id,
                material=msg.material,
                status="duplicate_request_id",
                average_monthly_consumption=0.0,
                estimated_lead_time_demand=0.0,
                reorder_point=0.0,
                suggested_replenishment=0.0,
                unit=msg.unit,
                explanation="This demand forecast request ID is already being processed.",
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(DEMAND_FORECAST_AGENT_ADDRESS, msg)
    ctx.logger.info(f"Forwarded demand forecast {msg.request_id}")


@procurement_manager.on_message(model=DemandForecastResponse)
async def return_demand_forecast(
    ctx: Context, sender: str, msg: DemandForecastResponse
):
    if not DEMAND_FORECAST_AGENT_ADDRESS or sender != DEMAND_FORECAST_AGENT_ADDRESS:
        ctx.logger.warning("Ignored demand forecast response from an untrusted sender.")
        return

    key = f"demand_requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for demand forecast {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned demand forecast {msg.request_id}")


@procurement_manager.on_message(model=FollowUpUpdateRequest)
async def route_follow_up_update(
    ctx: Context, sender: str, msg: FollowUpUpdateRequest
):
    if not FOLLOW_UP_AGENT_ADDRESS:
        await ctx.send(
            sender,
            FollowUpUpdateResponse(
                request_id=msg.request_id,
                po_reference=msg.po_reference,
                status="route_not_configured",
                alert="",
                summary="Follow-up Agent address is not configured.",
                next_action="Configure the Follow-up Agent address.",
            ),
        )
        return

    if not msg.request_id.strip() or not msg.po_reference.strip() or not msg.update_status.strip():
        await ctx.send(
            sender,
            FollowUpUpdateResponse(
                request_id=msg.request_id or "invalid",
                po_reference=msg.po_reference,
                status="invalid_request",
                alert="",
                summary="Request ID, PO reference and update status are required.",
                next_action="Correct the missing fields and resubmit.",
            ),
        )
        return

    key = f"follow_up_requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            FollowUpUpdateResponse(
                request_id=msg.request_id,
                po_reference=msg.po_reference,
                status="duplicate_request_id",
                alert="",
                summary="This follow-up request ID is already being processed.",
                next_action="Use a unique request ID.",
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(FOLLOW_UP_AGENT_ADDRESS, msg)
    ctx.logger.info(f"Forwarded follow-up update {msg.request_id}")


@procurement_manager.on_message(model=FollowUpUpdateResponse)
async def return_follow_up_update(
    ctx: Context, sender: str, msg: FollowUpUpdateResponse
):
    if not FOLLOW_UP_AGENT_ADDRESS or sender != FOLLOW_UP_AGENT_ADDRESS:
        ctx.logger.warning("Ignored follow-up response from an untrusted sender.")
        return

    key = f"follow_up_requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for follow-up {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned follow-up status {msg.request_id}")


@procurement_manager.on_message(model=PurchaseOrderDraftRequest)
async def route_purchase_order_draft(
    ctx: Context, sender: str, msg: PurchaseOrderDraftRequest
):
    if not PURCHASE_ORDER_AGENT_ADDRESS:
        await ctx.send(
            sender,
            PurchaseOrderDraftResponse(
                request_id=msg.request_id,
                status="route_not_configured",
                draft_reference="",
                draft_text="Purchase Order Agent address is not configured.",
                total_value=0.0,
                currency=msg.currency,
                approval_required=True,
                release_allowed=False,
                review_checks=[],
            ),
        )
        return

    if (
        not msg.request_id.strip()
        or not msg.supplier_name.strip()
        or not msg.material.strip()
        or not msg.specification.strip()
        or not msg.unit.strip()
        or not msg.currency.strip()
        or not math.isfinite(msg.quantity)
        or not math.isfinite(msg.unit_price)
        or msg.quantity <= 0
        or msg.unit_price < 0
    ):
        await ctx.send(
            sender,
            PurchaseOrderDraftResponse(
                request_id=msg.request_id or "invalid",
                status="invalid_request",
                draft_reference="",
                draft_text="Required PO fields or numeric values are invalid.",
                total_value=0.0,
                currency=msg.currency,
                approval_required=True,
                release_allowed=False,
                review_checks=[],
            ),
        )
        return

    key = f"po_requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            PurchaseOrderDraftResponse(
                request_id=msg.request_id,
                status="duplicate_request_id",
                draft_reference="",
                draft_text="This PO draft request ID is already being processed.",
                total_value=0.0,
                currency=msg.currency,
                approval_required=True,
                release_allowed=False,
                review_checks=[],
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(PURCHASE_ORDER_AGENT_ADDRESS, msg)
    ctx.logger.info(f"Forwarded PO draft request {msg.request_id}")


@procurement_manager.on_message(model=PurchaseOrderDraftResponse)
async def return_purchase_order_draft(
    ctx: Context, sender: str, msg: PurchaseOrderDraftResponse
):
    if not PURCHASE_ORDER_AGENT_ADDRESS or sender != PURCHASE_ORDER_AGENT_ADDRESS:
        ctx.logger.warning("Ignored PO draft response from an untrusted sender.")
        return

    key = f"po_requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for PO draft {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned PO draft {msg.request_id}")


@procurement_manager.on_message(model=NegotiationPlanRequest)
async def route_negotiation_plan(
    ctx: Context, sender: str, msg: NegotiationPlanRequest
):
    if not NEGOTIATION_AGENT_ADDRESS:
        await ctx.send(
            sender,
            NegotiationPlanResponse(
                request_id=msg.request_id,
                status="route_not_configured",
                price_gap_percent=0.0,
                suggested_counteroffer=0.0,
                draft_message="Negotiation Agent address is not configured.",
                review_notes=[],
            ),
        )
        return

    if (
        not msg.request_id.strip()
        or not msg.supplier_name.strip()
        or not msg.currency.strip()
        or not math.isfinite(msg.current_unit_price)
        or not math.isfinite(msg.target_unit_price)
        or not math.isfinite(msg.quantity)
        or msg.current_unit_price <= 0
        or msg.target_unit_price < 0
        or msg.quantity <= 0
    ):
        await ctx.send(
            sender,
            NegotiationPlanResponse(
                request_id=msg.request_id or "invalid",
                status="invalid_request",
                price_gap_percent=0.0,
                suggested_counteroffer=0.0,
                draft_message="Supplier, currency, positive quantity and valid prices are required.",
                review_notes=[],
            ),
        )
        return

    key = f"negotiation_requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            NegotiationPlanResponse(
                request_id=msg.request_id,
                status="duplicate_request_id",
                price_gap_percent=0.0,
                suggested_counteroffer=0.0,
                draft_message="This negotiation request ID is already being processed.",
                review_notes=[],
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(NEGOTIATION_AGENT_ADDRESS, msg)
    ctx.logger.info(f"Forwarded negotiation plan request {msg.request_id}")


@procurement_manager.on_message(model=NegotiationPlanResponse)
async def return_negotiation_plan(
    ctx: Context, sender: str, msg: NegotiationPlanResponse
):
    if not NEGOTIATION_AGENT_ADDRESS or sender != NEGOTIATION_AGENT_ADDRESS:
        ctx.logger.warning("Ignored negotiation response from an untrusted sender.")
        return

    key = f"negotiation_requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for negotiation request {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned negotiation plan {msg.request_id}")


@procurement_manager.on_message(model=RFQPreparationRequest)
async def route_rfq_preparation(
    ctx: Context, sender: str, msg: RFQPreparationRequest
):
    if not RFQ_AGENT_ADDRESS:
        await ctx.send(
            sender,
            RFQPreparationResponse(
                request_id=msg.request_id,
                status="route_not_configured",
                subject="",
                draft_body="RFQ Agent address is not configured.",
                checklist=[],
            ),
        )
        return

    if (
        not msg.request_id.strip()
        or not msg.material.strip()
        or not msg.specification.strip()
        or not math.isfinite(msg.quantity)
        or msg.quantity <= 0
        or not msg.unit.strip()
        or not msg.delivery_location.strip()
        or not msg.response_deadline.strip()
    ):
        await ctx.send(
            sender,
            RFQPreparationResponse(
                request_id=msg.request_id or "invalid",
                status="invalid_request",
                subject="",
                draft_body="Required RFQ fields are missing or invalid.",
                checklist=[],
            ),
        )
        return

    key = f"rfq_requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            RFQPreparationResponse(
                request_id=msg.request_id,
                status="duplicate_request_id",
                subject="",
                draft_body="This RFQ request ID is already being processed.",
                checklist=[],
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(RFQ_AGENT_ADDRESS, msg)
    ctx.logger.info(f"Forwarded RFQ preparation request {msg.request_id}")


@procurement_manager.on_message(model=RFQPreparationResponse)
async def return_rfq_preparation(
    ctx: Context, sender: str, msg: RFQPreparationResponse
):
    if not RFQ_AGENT_ADDRESS or sender != RFQ_AGENT_ADDRESS:
        ctx.logger.warning("Ignored RFQ response from an untrusted sender.")
        return

    key = f"rfq_requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for RFQ {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned RFQ draft {msg.request_id}")


@procurement_manager.on_message(model=QuotationAnalysisRequest)
async def route_quotation_analysis(
    ctx: Context, sender: str, msg: QuotationAnalysisRequest
):
    if not QUOTATION_ANALYSIS_ADDRESS:
        await ctx.send(
            sender,
            QuotationAnalysisResponse(
                request_id=msg.request_id,
                status="route_not_configured",
                summary="Quotation Analysis Agent address is not configured.",
                ranked_quotations=[],
            ),
        )
        return

    if (
        not msg.request_id.strip()
        or not math.isfinite(msg.quantity)
        or msg.quantity <= 0
        or not msg.quotations
    ):
        await ctx.send(
            sender,
            QuotationAnalysisResponse(
                request_id=msg.request_id or "invalid",
                status="invalid_request",
                summary="A request ID, positive quantity and at least one quotation are required.",
                ranked_quotations=[],
            ),
        )
        return

    key = f"quotation_requester:{msg.request_id}"
    if ctx.storage.has(key):
        await ctx.send(
            sender,
            QuotationAnalysisResponse(
                request_id=msg.request_id,
                status="duplicate_request_id",
                summary="This quotation request ID is already being processed.",
                ranked_quotations=[],
            ),
        )
        return

    ctx.storage.set(key, sender)
    await ctx.send(QUOTATION_ANALYSIS_ADDRESS, msg)
    ctx.logger.info(f"Forwarded quotation analysis request {msg.request_id}")


@procurement_manager.on_message(model=QuotationAnalysisResponse)
async def return_quotation_analysis(
    ctx: Context, sender: str, msg: QuotationAnalysisResponse
):
    if not QUOTATION_ANALYSIS_ADDRESS or sender != QUOTATION_ANALYSIS_ADDRESS:
        ctx.logger.warning("Ignored quotation response from an untrusted sender.")
        return

    key = f"quotation_requester:{msg.request_id}"
    if not ctx.storage.has(key):
        ctx.logger.warning(f"No requester found for quotation request {msg.request_id}")
        return

    requester = ctx.storage.get(key)
    await ctx.send(requester, msg)
    ctx.storage.remove(key)
    ctx.logger.info(f"Returned quotation analysis {msg.request_id}")


# Synchronous query handlers used only by the authenticated browser bridge.
# Existing on_message handlers remain available for native agent-to-agent traffic.
async def _query_specialist(ctx, address, message, response_type, fallback):
    if not address:
        return fallback("route_not_configured")
    try:
        response, _status = await ctx.send_and_receive(
            address, message, response_type=response_type, timeout=60
        )
        if response is None:
            return fallback("specialist_timeout")
        return response
    except Exception:
        ctx.logger.exception("Specialist query failed")
        return fallback("specialist_unavailable")




@procurement_manager.on_query(model=RFQTeamStartRequest, replies={RFQTeamStartResponse})
async def start_coordinated_rfq_team(ctx: Context, sender: str, msg: RFQTeamStartRequest):
    """Acknowledge the six-agent workflow and expose dependency-aware stages.

    Specialists are deliberately not run with fabricated inputs: quotation
    analysis waits for actual supplier quotations; negotiation waits for
    analysis; PO drafting waits for a human award decision; follow-up waits
    for an approved PO; and forecasting waits for inventory/consumption data.
    """
    if not msg.rfq_id.strip() or not msg.request_number.strip() or not msg.items:
        response = RFQTeamStartResponse(
            rfq_id=msg.rfq_id or "invalid",
            status="invalid_request",
            agents=[RFQTeamAgentStatus(
                agent_key="procurement_manager",
                status="invalid_request",
                detail="RFQ ID, purchase request number and at least one item are required.",
            )],
        )
        await ctx.send(sender, response)
        return

    agents = [
        RFQTeamAgentStatus(
            agent_key="procurement_manager",
            status="active",
            detail="Coordinating the approved purchase request and RFQ workflow.",
        ),
        RFQTeamAgentStatus(
            agent_key="quotation_analysis",
            status="waiting_for_quotations" if QUOTATION_ANALYSIS_ADDRESS else "not_configured",
            detail="Will compare price, compliance, payment terms and delivery after supplier quotations arrive." if QUOTATION_ANALYSIS_ADDRESS else "Quotation Analysis Agent address is not configured.",
        ),
        RFQTeamAgentStatus(
            agent_key="negotiation",
            status="waiting_for_quotation_analysis" if NEGOTIATION_AGENT_ADDRESS else "not_configured",
            detail="Will prepare negotiation recommendations after quotation analysis; no supplier commitment is made." if NEGOTIATION_AGENT_ADDRESS else "Negotiation Agent address is not configured.",
        ),
        RFQTeamAgentStatus(
            agent_key="purchase_orders",
            status="waiting_for_human_award" if PURCHASE_ORDER_AGENT_ADDRESS else "not_configured",
            detail="Will prepare a draft only after a human approves the supplier award; it cannot release a PO." if PURCHASE_ORDER_AGENT_ADDRESS else "Purchase Orders Agent address is not configured.",
        ),
        RFQTeamAgentStatus(
            agent_key="supplier_follow_up",
            status="waiting_for_purchase_order" if FOLLOW_UP_AGENT_ADDRESS else "not_configured",
            detail="Will track supplier acknowledgement and delivery after an approved PO exists." if FOLLOW_UP_AGENT_ADDRESS else "Supplier Follow-up Agent address is not configured.",
        ),
        RFQTeamAgentStatus(
            agent_key="inventory_demand_forecasting",
            status="waiting_for_inventory_data" if (INVENTORY_AGENT_ADDRESS and DEMAND_FORECAST_AGENT_ADDRESS) else "not_configured",
            detail="Will assess stock and forecast demand when inventory and consumption data are available." if (INVENTORY_AGENT_ADDRESS and DEMAND_FORECAST_AGENT_ADDRESS) else "Inventory and Demand Forecasting Agent addresses are not fully configured.",
        ),
    ]
    await ctx.send(sender, RFQTeamStartResponse(
        rfq_id=msg.rfq_id,
        status="accepted",
        agents=agents,
    ))


@procurement_manager.on_query(model=SupplierResearchRequest, replies={SupplierResearchResponse})
async def query_supplier_research(ctx: Context, sender: str, msg: SupplierResearchRequest):
    response = await _query_specialist(
        ctx, SUPPLIER_RESEARCH_ADDRESS, msg, SupplierResearchResponse,
        lambda status: SupplierResearchResponse(
            request_id=msg.request_id, status=status,
            summary="Supplier research is unavailable; no supplier has been verified.",
            suppliers=[],
        ),
    )
    await ctx.send(sender, response)


@procurement_manager.on_query(model=QuotationAnalysisRequest, replies={QuotationAnalysisResponse})
async def query_quotation_analysis(ctx: Context, sender: str, msg: QuotationAnalysisRequest):
    response = await _query_specialist(
        ctx, QUOTATION_ANALYSIS_ADDRESS, msg, QuotationAnalysisResponse,
        lambda status: QuotationAnalysisResponse(
            request_id=msg.request_id, status=status,
            summary="Quotation Analysis Agent did not return a result.",
            ranked_quotations=[],
        ),
    )
    await ctx.send(sender, response)


@procurement_manager.on_query(model=RFQPreparationRequest, replies={RFQPreparationResponse})
async def query_rfq_preparation(ctx: Context, sender: str, msg: RFQPreparationRequest):
    response = await _query_specialist(
        ctx, RFQ_AGENT_ADDRESS, msg, RFQPreparationResponse,
        lambda status: RFQPreparationResponse(
            request_id=msg.request_id, status=status, subject="",
            draft_body="RFQ Agent did not return a result.", checklist=[],
        ),
    )
    await ctx.send(sender, response)


@procurement_manager.on_query(model=NegotiationPlanRequest, replies={NegotiationPlanResponse})
async def query_negotiation_plan(ctx: Context, sender: str, msg: NegotiationPlanRequest):
    response = await _query_specialist(
        ctx, NEGOTIATION_AGENT_ADDRESS, msg, NegotiationPlanResponse,
        lambda status: NegotiationPlanResponse(
            request_id=msg.request_id, status=status, price_gap_percent=0.0,
            suggested_counteroffer=0.0,
            draft_message="Negotiation Agent did not return a result.", review_notes=[],
        ),
    )
    await ctx.send(sender, response)


@procurement_manager.on_query(model=PurchaseOrderDraftRequest, replies={PurchaseOrderDraftResponse})
async def query_purchase_order_draft(ctx: Context, sender: str, msg: PurchaseOrderDraftRequest):
    response = await _query_specialist(
        ctx, PURCHASE_ORDER_AGENT_ADDRESS, msg, PurchaseOrderDraftResponse,
        lambda status: PurchaseOrderDraftResponse(
            request_id=msg.request_id, status=status, draft_reference="",
            draft_text="PO Agent did not return a result.", total_value=0.0,
            currency=msg.currency, approval_required=True, release_allowed=False,
            review_checks=["Human approval is mandatory before release."],
        ),
    )
    # Enforce the financial safety boundary at the manager, too.
    response.approval_required = True
    response.release_allowed = False
    await ctx.send(sender, response)


@procurement_manager.on_query(model=FollowUpUpdateRequest, replies={FollowUpUpdateResponse})
async def query_follow_up(ctx: Context, sender: str, msg: FollowUpUpdateRequest):
    response = await _query_specialist(
        ctx, FOLLOW_UP_AGENT_ADDRESS, msg, FollowUpUpdateResponse,
        lambda status: FollowUpUpdateResponse(
            request_id=msg.request_id, po_reference=msg.po_reference,
            status=status, alert="", summary="Follow-up Agent did not return a result.",
            next_action="Check the Follow-up Agent configuration and retry.",
        ),
    )
    await ctx.send(sender, response)


@procurement_manager.on_query(model=InventoryUpdateRequest, replies={InventoryUpdateResponse})
async def query_inventory(ctx: Context, sender: str, msg: InventoryUpdateRequest):
    response = await _query_specialist(
        ctx, INVENTORY_AGENT_ADDRESS, msg, InventoryUpdateResponse,
        lambda status: InventoryUpdateResponse(
            request_id=msg.request_id, item_code=msg.item_code, status=status,
            on_hand=msg.on_hand, reorder_required=False,
            suggested_reorder_quantity=0.0, alert="Inventory Agent did not return a result.",
        ),
    )
    await ctx.send(sender, response)


@procurement_manager.on_query(model=DemandForecastRequest, replies={DemandForecastResponse})
async def query_demand_forecast(ctx: Context, sender: str, msg: DemandForecastRequest):
    response = await _query_specialist(
        ctx, DEMAND_FORECAST_AGENT_ADDRESS, msg, DemandForecastResponse,
        lambda status: DemandForecastResponse(
            request_id=msg.request_id, material=msg.material, status=status,
            average_monthly_consumption=0.0, estimated_lead_time_demand=0.0,
            reorder_point=0.0, suggested_replenishment=0.0, unit=msg.unit,
            explanation="Demand Forecast Agent did not return a result.",
        ),
    )
    await ctx.send(sender, response)



if __name__ == "__main__":
    procurement_manager.run()
