from uagents import Model, Protocol


class SupplierCandidate(Model):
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


supplier_research_protocol = Protocol(
    name="NOVA_Supplier_Research",
    version="1.0.0",
)
