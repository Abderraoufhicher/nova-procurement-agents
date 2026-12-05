from uagents import Model


class SupplierCandidate(Model):
    """A public discovery lead; verification_status must remain explicit."""
    company_name: str
    country: str
    website: str
    contact_email: str
    notes: str
    source_url: str = ""
    retrieved_at: str = ""
    verification_status: str = "unverified"


class SupplierResearchRequest(Model):
    request_id: str
    material: str
    specification: str
    delivery_location: str
    required_quantity: float


class SupplierResearchResponse(Model):
    request_id: str
    status: str
    summary: str
    suppliers: list[SupplierCandidate]


class QuotationLine(Model):
    supplier_name: str
    unit_price: float
    currency: str
    delivery_days: int
    payment_terms: str
    quotation_reference: str


class QuotationAnalysisRequest(Model):
    request_id: str
    quantity: float
    quotations: list[QuotationLine]


class RankedQuotation(Model):
    supplier_name: str
    currency: str
    unit_price: float
    quantity: float
    total_price: float
    delivery_days: int
    payment_terms: str
    quotation_reference: str


class QuotationAnalysisResponse(Model):
    request_id: str
    status: str
    summary: str
    ranked_quotations: list[RankedQuotation]


class RFQPreparationRequest(Model):
    request_id: str
    material: str
    specification: str
    quantity: float
    unit: str
    delivery_location: str
    required_delivery_date: str
    response_deadline: str
    payment_terms: str
    requested_documents: list[str]


class RFQPreparationResponse(Model):
    request_id: str
    status: str
    subject: str
    draft_body: str
    checklist: list[str]


class HistoricalPriceRecord(Model):
    """A verified historical purchase/quotation price supplied by NOVA."""
    date: str
    supplier_name: str
    material: str
    specification: str
    quantity: float
    unit: str
    unit_price: float
    currency: str
    source_type: str = "purchase_order"
    source_reference: str = ""


class NegotiationPlanRequest(Model):
    request_id: str
    supplier_name: str
    current_unit_price: float
    target_unit_price: float
    currency: str
    quantity: float
    delivery_days: int
    payment_terms: str
    objectives: list[str]
    constraints: list[str]
    material: str = ""
    specification: str = ""
    unit: str = ""
    historical_prices: list[HistoricalPriceRecord] = []


class NegotiationPlanResponse(Model):
    request_id: str
    status: str
    price_gap_percent: float
    suggested_counteroffer: float
    draft_message: str
    review_notes: list[str]


class PurchaseOrderDraftRequest(Model):
    request_id: str
    supplier_name: str
    supplier_address: str
    quotation_reference: str
    material: str
    specification: str
    quantity: float
    unit: str
    unit_price: float
    currency: str
    delivery_location: str
    required_delivery_date: str
    payment_terms: str
    incoterm: str
    notes: str


class PurchaseOrderDraftResponse(Model):
    request_id: str
    status: str
    draft_reference: str
    draft_text: str
    total_value: float
    currency: str
    approval_required: bool
    release_allowed: bool
    review_checks: list[str]


class FollowUpUpdateRequest(Model):
    request_id: str
    po_reference: str
    supplier_name: str
    update_status: str
    promised_delivery_date: str
    actual_delivery_date: str
    tracking_reference: str
    notes: str


class FollowUpUpdateResponse(Model):
    request_id: str
    po_reference: str
    status: str
    alert: str
    summary: str
    next_action: str


class InventoryUpdateRequest(Model):
    request_id: str
    item_code: str
    material: str
    location: str
    on_hand: float
    minimum_stock: float
    reorder_quantity: float
    unit: str


class InventoryUpdateResponse(Model):
    request_id: str
    item_code: str
    status: str
    on_hand: float
    reorder_required: bool
    suggested_reorder_quantity: float
    alert: str


class DemandForecastRequest(Model):
    request_id: str
    material: str
    monthly_consumption: list[float]
    lead_time_days: int
    safety_stock: float
    current_stock: float
    unit: str


class DemandForecastResponse(Model):
    request_id: str
    material: str
    status: str
    average_monthly_consumption: float
    estimated_lead_time_demand: float
    reorder_point: float
    suggested_replenishment: float
    unit: str
    explanation: str


class RFQAgentTaskState(Model):
    agent_key: str
    status: str
    detail: str


class RFQTeamStartRequest(Model):
    rfq_id: str
    request_number: str
    items: list[str]
    supplier_names: list[str]
    company_id: str = ""
    purchase_request_id: str = ""


class RFQTeamStartResponse(Model):
    rfq_id: str
    status: str
    agents: list[RFQAgentTaskState]
