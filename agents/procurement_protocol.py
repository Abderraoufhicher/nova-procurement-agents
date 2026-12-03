from uagents import Model


class SupplierCandidate(Model):
    """A supplier record. Populate only with verified source information."""

    company_name: str
    country: str
    website: str
    contact_email: str
    notes: str


class SupplierResearchRequest(Model):
    """A request routed from the manager to the supplier research agent."""

    request_id: str
    material: str
    specification: str
    delivery_location: str
    required_quantity: float


class SupplierResearchResponse(Model):
    """Research result or an explicit status explaining why it is unavailable."""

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
