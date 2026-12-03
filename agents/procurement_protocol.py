from uagents import Model


class SupplierCandidate(Model):
    """A supplier record. Populate only with verified source information."""
    company_name: str
    country: str
    website: str
    contact_email: str
    notes: str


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
